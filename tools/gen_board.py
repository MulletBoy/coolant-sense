#!/usr/bin/env python3
"""Generate coolant-sense.kicad_pcb + .kicad_pro from code.

Board frame: x along the board (0 = mating edge with the motherboard header),
y across the board (KiCad y points down). Everything is offset by ORIGIN when written.
Run from the project root:  python3 -I tools/gen_board.py
"""
import copy, json, math, os, sys, uuid
sys.path.insert(0, os.path.dirname(__file__))
from sexp import parse, dump, find, first, Sym

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FP_DIR = os.path.join(ROOT, 'lib', 'coolant-sense.pretty')
OUT = os.path.join(ROOT, 'coolant-sense.kicad_pcb')
ORIGIN = (100.0, 100.0)

BOARD_W = 13.0          # across (y), same as a USB header plug
BOARD_L = 40.7          # far end (x)
X_START = 8.0           # PCB front edge: J1's face (x=0) overhangs it by 8.0 mm. The motherboard
                        # header is a ~9 mm shrouded box; J1 slides ~6.5-7 mm in, PCB stays clear of the rim
Y0, Y1 = -BOARD_W / 2, BOARD_W / 2

NETS = ['', 'GND', 'VBUS', '3V3', 'USB_DN', 'USB_DP', 'T1_ADC', 'T1_IN', 'SENSE_GND',
        'NRST', 'BOOT0', 'SWDIO', 'SWCLK', 'V5_ADC', 'V5_IN', 'TACH', 'TACH_IN', 'NTC_ADC',
        'LED', 'LED_A', 'EXP1', 'EXP2']
NID = {n: i for i, n in enumerate(NETS)}

W_SIG, W_PWR = 0.2, 0.3
VIA = (0.6, 0.3)

# ---------------------------------------------------------------- parts
# ref, footprint, x, y, rot, side, value, lcsc, {pad: net}
COL_X = 33.5      # column of small parts right of U1
PARTS = [
    ('J1', 'PinSocket_2x05_P2.54mm_Horizontal', 12.57, -5.08, 0, 'F', 'A2541HWR-2x5P', 'C5362476',
     {'1': 'VBUS', '3': 'USB_DN', '5': 'USB_DP', '7': 'GND', '8': 'GND'}),
    ('U2', 'SOT-23-6', 17.5, 0.9, 0, 'F', 'USBLC6-2SC6', 'C7519',
     {'1': 'USB_DN', '6': 'USB_DN', '3': 'USB_DP', '4': 'USB_DP', '2': 'GND', '5': 'VBUS'}),
    ('U3', 'SOT-23', 17.5, -4.6, 180, 'F', 'XC6206P332MR', 'C5446',
     {'1': 'GND', '2': '3V3', '3': 'VBUS'}),
    ('C2', 'C_0402_1005Metric', 14.9, -3.4, 90, 'F', '1uF', 'C52923', {'2': 'VBUS', '1': 'GND'}),
    ('C3', 'C_0402_1005Metric', 20.3, -4.9, 90, 'F', '4.7uF', 'C23733', {'2': '3V3', '1': 'GND'}),
    ('U1', 'TSSOP-20_4.4x6.5mm_P0.65mm', 28.0, 0.0, 180, 'F', 'STM32F042F6P6', 'C2969989',
     {'1': 'BOOT0', '2': 'LED', '4': 'NRST', '5': '3V3', '7': 'NTC_ADC', '8': 'TACH', '9': 'V5_ADC',
      '10': 'T1_ADC', '11': 'EXP1', '12': 'EXP2', '15': 'GND', '16': '3V3',
      '17': 'USB_DN', '18': 'USB_DP', '19': 'SWDIO', '20': 'SWCLK'}),
    ('C4', 'C_0402_1005Metric', 23.3, -0.6, 90, 'F', '100nF', 'C1525', {'1': '3V3', '2': 'GND'}),
    ('SW1', 'SW_SPST_TS-1088-xR020', 18.5, 4.55, 0, 'F', 'TS-1088R-02026', 'C455280', {'1': 'BOOT0', '2': '3V3'}),
    # top strip above U1: T1 divider and PowerBoard-5V sense divider (330k / 470k / 100nF)
    ('R1', 'R_0402_1005Metric', 33.6, -4.05, 0, 'F', '330k 1%', 'C25778', {'1': 'T1_ADC', '2': 'T1_IN'}),
    ('R2', 'R_0402_1005Metric', 31.6, -4.05, 0, 'F', '470k 1%', 'C25790', {'1': 'T1_ADC', '2': 'GND'}),
    ('C1', 'C_0402_1005Metric', 29.6, -4.05, 0, 'F', '100nF', 'C1525', {'1': 'T1_ADC', '2': 'GND'}),
    ('R5', 'R_0402_1005Metric', 33.6, -5.7, 0, 'F', '330k 1%', 'C25778', {'1': 'V5_ADC', '2': 'V5_IN'}),
    ('R6', 'R_0402_1005Metric', 29.6, -5.7, 180, 'F', '470k 1%', 'C25790', {'1': 'V5_ADC', '2': 'GND'}),
    ('C8', 'C_0402_1005Metric', 31.6, -5.7, 0, 'F', '100nF', 'C1525', {'1': 'V5_ADC', '2': 'GND'}),
    ('D3', 'D_SOD-323', 26.9, -4.6, 0, 'F', '1N5819WS', 'C191023', {'1': '3V3', '2': 'TACH'}),
    # column right of U1 (0402, 0.95 mm pitch), ordered like U1's right-hand pins
    ('R8', 'R_0402_1005Metric', COL_X, -1.9, 0, 'F', '4.7k', 'C25900', {'1': 'TACH', '2': 'TACH_IN'}),
    ('R10', 'R_0402_1005Metric', COL_X, -0.95, 0, 'F', '10k 1%', 'C25744', {'1': 'NTC_ADC', '2': '3V3'}),
    ('RT1', 'R_0402_1005Metric', COL_X, 0.0, 0, 'F', 'NCP15XH103F03RC 10k B3380', 'C77131', {'1': 'NTC_ADC', '2': 'GND'}),
    ('C5', 'C_0402_1005Metric', COL_X, 0.95, 0, 'F', '1uF', 'C52923', {'1': '3V3', '2': 'GND'}),
    ('C7', 'C_0402_1005Metric', COL_X, 1.9, 0, 'F', '100nF', 'C1525', {'1': 'NRST', '2': 'GND'}),
    ('R11', 'R_0402_1005Metric', COL_X, 2.85, 0, 'F', '1k', 'C11702', {'1': 'LED', '2': 'LED_A'}),
    ('R3', 'R_0402_1005Metric', COL_X, 5.7, 0, 'F', '4.7k', 'C25900', {'1': 'GND', '2': 'SENSE_GND'}),
    ('R4', 'R_0402_1005Metric', 22.3, 5.4, 90, 'F', '10k', 'C25744', {'1': 'BOOT0', '2': 'GND'}),
    ('D2', 'LED_0603_1608Metric', 29.0, 5.4, 0, 'F', 'red 0603', 'C2286', {'1': 'GND', '2': 'LED_A'}),
    # 2x2 right-angle header (pad 2 = PowerBoard 5 V sense), pins toward the top long edge (tips ~0.7 mm past it: a 2x2 can't fit inside 13 mm)
    # pad 1 (36.38,5.35) T1 | pad 3 (38.92,5.35) GND | pad 2 (36.38,2.81) 5V | pad 4 (38.92,2.81) RPM
    ('J3', 'PinHeader_2x02_P2.54mm_Horizontal', 36.38, 5.35, 90, 'F', 'A2541WR-2x2P', 'C239333',
     {'1': 'T1_IN', '3': 'SENSE_GND', '2': 'V5_IN', '4': 'TACH_IN'}),
    # bottom-side test pads (bare copper, nothing assembled)
    ('TP1', 'TestPoint_Pad_D1.0mm', 22.4, 4.4, 0, 'B', 'SWDIO', '', {'1': 'SWDIO'}),
    ('TP2', 'TestPoint_Pad_D1.0mm', 24.9, 5.0, 0, 'B', 'SWCLK', '', {'1': 'SWCLK'}),
    ('TP3', 'TestPoint_Pad_D1.0mm', 27.4, 5.0, 0, 'B', 'GND', '', {'1': 'GND'}),
    ('TP4', 'TestPoint_Pad_D1.0mm', 30.9, 5.0, 0, 'B', '3V3', '', {'1': '3V3'}),
    # bottom-side expansion pads, 2.54 mm pitch: 3V3, GND, PA6, PA5
    ('XP1', 'TestPoint_Pad_1.5x1.5mm', 18.8, -5.3, 0, 'B', '3V3', '', {'1': '3V3'}),
    ('XP2', 'TestPoint_Pad_1.5x1.5mm', 21.34, -5.3, 0, 'B', 'GND', '', {'1': 'GND'}),
    ('XP3', 'TestPoint_Pad_1.5x1.5mm', 23.88, -5.3, 0, 'B', 'PA6', '', {'1': 'EXP2'}),
    ('XP4', 'TestPoint_Pad_1.5x1.5mm', 26.42, -5.3, 0, 'B', 'PA5', '', {'1': 'EXP1'}),
]

# ---------------------------------------------------------------- routing
# Hand routes (locked). Everything else is autorouted by Freerouting (tools/route.sh).
# Each route: (net, layer, width, [points]); a point is (x, y) or 'REF.PAD'.
F, B = 'F.Cu', 'B.Cu'
ROUTES = [
    # USB data: header -> ESD -> MCU
    ('USB_DN', F, W_SIG, ['J1.3', (13.9, -1.2), (14.3, -0.05), 'U2.1']),
    ('USB_DN', F, W_SIG, ['U2.6', (21.0, -0.05), (21.0, 0.975), 'U1.17']),
    ('USB_DN', F, W_SIG, ['U2.1', 'U2.6']),   # flow-through under ESD (pins 1/6 bonded)
    ('USB_DP', F, W_SIG, ['U2.3', 'U2.4']),
    ('USB_DP', F, W_SIG, ['J1.5', (13.75, 0.0), (13.75, 1.85), 'U2.3']),
    ('USB_DP', F, W_SIG, ['U2.4', (21.8, 1.85), (22.1, 1.625), 'U1.18']),
    # VBUS: header -> LDO in (+C2), via to bottom -> ESD VBUS
    ('VBUS', F, W_PWR, ['J1.1', (14.0, -5.08), (14.9, -4.6), 'U3.3']),
    ('VBUS', F, W_PWR, [(14.9, -4.6), 'C2.2']),
    ('VBUS', B, W_PWR, [(14.9, -4.6), (19.6, 0.9)]),
    ('VBUS', F, W_PWR, ['U2.5', (19.6, 0.9)]),
    # LDO out -> C3 -> MCU VDD/C4
    ('3V3', F, W_PWR, ['U3.2', (19.6, -5.55), 'C3.2']),
    ('3V3', F, W_PWR, ['C3.2', (22.6, -5.38), (22.6, -0.12), 'C4.1']),
    ('3V3', F, W_SIG, ['U1.16', (23.3, 0.325), 'C4.1']),
    ('3V3', F, W_SIG, ['D3.1', (22.6, -4.6)]),   # tach clamp cathode to the 3V3 feed
    # right-hand fan-out from U1 to the parts column (pin order matches column order)
    ('TACH', F, W_SIG, ['U1.8', (32.45, -1.625), (32.45, -1.9), 'R8.1']),
    ('NTC_ADC', F, W_SIG, ['U1.7', (32.4, -0.975), 'R10.1']),
    ('NTC_ADC', F, W_SIG, ['R10.1', 'RT1.1']),
    ('3V3', F, W_SIG, ['U1.5', (32.45, 0.325), (32.45, 0.95), 'C5.1']),
    ('NRST', F, W_SIG, ['U1.4', (31.95, 0.975), (31.95, 1.9), 'C7.1']),
    ('LED', F, W_SIG, ['U1.2', (32.45, 2.275), (32.45, 2.85), 'R11.1']),
    # 3V3 bridge to the right-hand side (under U1 on the bottom layer)
    ('3V3', B, W_SIG, [(22.6, -2.4), (23.6, -3.0), (30.6, -3.0), (31.95, -1.65), (31.95, 0.3)]),
    # T1 divider node: in the gap between U1's pins and the T1 row
    ('T1_ADC', F, W_SIG, ['U1.10', (30.86, -3.43)]),
    ('T1_ADC', F, W_SIG, [(29.12, -3.43), (33.12, -3.43)]),
    ('T1_ADC', F, W_SIG, [(29.12, -3.43), 'C1.1']),
    ('T1_ADC', F, W_SIG, [(31.12, -3.43), 'R2.1']),
    ('T1_ADC', F, W_SIG, [(33.12, -3.43), 'R1.1']),
    # 5V-sense divider node: via beside pin 9, bottom-layer bus between the rows, vias up to the 5V row
    ('V5_ADC', F, W_SIG, ['U1.9', (32.1, -2.6)]),
    ('V5_ADC', B, W_SIG, [(32.1, -2.6), (31.4, -3.6), (31.12, -4.88)]),
    ('V5_ADC', B, W_SIG, [(31.12, -4.88), (31.6, -5.35), (32.6, -5.35), (33.12, -4.88)]),
    ('V5_ADC', F, W_SIG, ['R6.1', 'C8.1']),
    ('V5_ADC', F, W_SIG, [(31.12, -4.88), 'C8.1']),
    ('V5_ADC', F, W_SIG, [(33.12, -4.88), 'R5.1']),
    # divider-strip grounds: vias between the rows
    ('GND', F, W_SIG, [(29.09, -4.88), 'R6.2']),
    ('GND', F, W_SIG, [(30.08, -4.88), 'C1.2']),
    ('GND', F, W_SIG, ['R2.2', (32.08, -4.6), 'C8.2']),
    # BOOT0: pin 1 -> strip under U1 -> R4 (pull-down) -> BOOT button
    ('BOOT0', F, W_SIG, ['U1.1', (30.86, 3.9), (26.0, 3.9), (25.8, 4.6), (23.6, 4.6), (23.6, 5.95), (16.275, 5.95), 'SW1.1']),
    # 3V3 spurs on the bottom: to the BOOT button and to the 3V3 expansion pad
    ('3V3', B, W_SIG, [(22.6, -2.4), (21.6, -1.6), (21.6, 3.3)]),
    ('3V3', F, W_SIG, [(21.6, 3.3), 'SW1.2']),
    ('3V3', B, W_SIG, [(22.6, -2.4), (20.5, -4.0), 'XP1.1']),
    # NTC bias 3V3: R10's outer pad -> via -> bottom -> 3V3 bridge via
    ('3V3', F, W_SIG, ['R10.2', (34.65, -0.95)]),
    ('3V3', B, W_SIG, [(34.65, -0.95), (32.6, -0.35), (31.95, 0.3)]),
    # expansion: PA5 / PA6 straight down to their bottom pads
    ('EXP1', F, W_SIG, ['U1.11', (25.14, -3.6)]),
    ('EXP1', B, W_SIG, [(25.14, -3.6), 'XP4.1']),
    ('EXP2', F, W_SIG, ['U1.12', (24.0, -2.275), (24.0, -3.9)]),
    ('EXP2', B, W_SIG, [(24.0, -3.9), 'XP3.1']),
    # LED anode: R11 outer pad -> right channel -> under the BOOT0 run -> LED
    ('LED_A', F, W_SIG, ['R11.2', (34.65, 2.85), (34.65, 4.3), (30.4, 4.3), 'D2.2']),
    # connector nets on the bottom layer
    ('SENSE_GND', F, W_SIG, ['R3.2', (34.65, 5.7)]),
    ('SENSE_GND', B, W_SIG, [(34.65, 5.7), (35.0, 4.08), (38.0, 4.08), 'J3.3']),
    ('TACH_IN', F, W_SIG, ['R8.2', (34.75, -1.9)]),
    ('TACH_IN', B, W_SIG, [(34.75, -1.9), (35.6, -1.9), (36.3, 0.6), (38.0, 0.6), 'J3.4']),
    # GND locals at the front
    ('GND', F, W_SIG, ['U1.15', (24.0, -0.325), (24.0, -1.08), 'C4.2']),
    ('GND', F, W_SIG, ['C4.2', (23.3, -1.9)]),
    ('GND', F, W_PWR, ['U3.1', (19.4, -3.65), (20.0, -3.3)]),
    ('GND', F, W_PWR, ['C3.1', (20.0, -3.3)]),
    ('GND', F, W_PWR, ['C2.1', (14.9, -1.9)]),
    ('GND', F, W_SIG, ['U2.2', (15.3, 0.9)]),
    # SWD to bottom test pads
    ('SWDIO', F, W_SIG, ['U1.19', (23.6, 2.6)]),
    ('SWDIO', B, W_SIG, [(23.6, 2.6), 'TP1.1']),
    ('SWCLK', F, W_SIG, ['U1.20', (25.14, 3.95)]),
    ('SWCLK', B, W_SIG, [(25.14, 3.95), 'TP2.1']),
]

VIAS = [  # (x, y, net) - locked
    (14.9, -4.6, 'VBUS'), (19.6, 0.9, 'VBUS'),
    (23.3, -1.9, 'GND'), (20.0, -3.3, 'GND'), (14.9, -1.9, 'GND'), (15.3, 0.9, 'GND'),
    (23.6, 2.6, 'SWDIO'), (25.14, 3.95, 'SWCLK'),
    (22.6, -2.4, '3V3'), (31.95, 0.3, '3V3'),
    (21.6, 3.3, '3V3'), (34.65, -0.95, '3V3'), (34.65, 5.7, 'SENSE_GND'), (34.75, -1.9, 'TACH_IN'), (25.14, -3.6, 'EXP1'), (24.0, -3.9, 'EXP2'),
    (32.1, -2.6, 'V5_ADC'), (31.12, -4.88, 'V5_ADC'), (33.12, -4.88, 'V5_ADC'),
    (29.09, -4.88, 'GND'), (30.08, -4.88, 'GND'), (32.08, -4.6, 'GND'),
    (26.4, 5.7, 'GND'), (31.6, 5.7, 'GND'), (35.2, 0.5, 'GND'), (21.34, -4.2, 'GND'),
    # stitching
    (8.6, -5.9, 'GND'), (8.6, 5.9, 'GND'), (40.1, 4.1, 'GND'),
    (13.9, 5.9, 'GND'), (28.0, -5.85, 'GND'), (35.0, -5.85, 'GND'), (40.1, -5.85, 'GND'), (40.1, -1.5, 'GND'),
]

SILK = [  # (text, x, y, layer, size, rot)
    ('KEY 9', 14.45, 4.6, 'F.SilkS', 0.8, 90),
    ('BOOT', 23.3, 4.6, 'F.SilkS', 0.7, 90),
    ('Coolant Sense v1', 25.5, -2.4, 'B.SilkS', 0.8, 0),
    ('3V3', 18.8, -3.6, 'B.SilkS', 0.7, 0),
    ('GND', 21.34, -3.6, 'B.SilkS', 0.7, 0),
    ('PA6', 23.88, -3.6, 'B.SilkS', 0.7, 0),
    ('PA5', 26.42, -3.6, 'B.SilkS', 0.7, 0),
    ('hi GND T1', 37.65, -2.4, 'B.SilkS', 0.7, 0),
    ('lo RPM 5V', 37.65, -3.5, 'B.SilkS', 0.7, 0),
    ('DIO', 22.4, 3.2, 'B.SilkS', 0.75, 0),
    ('CLK', 24.9, 3.7, 'B.SilkS', 0.75, 0),
    ('GND', 27.4, 3.7, 'B.SilkS', 0.75, 0),
    ('3V3', 30.9, 3.7, 'B.SilkS', 0.75, 0),
]


# ---------------------------------------------------------------- helpers
def uid():
    return str(uuid.uuid4())


def rot(x, y, deg):
    """KiCad rotation (degrees CCW on screen, y down)."""
    t = math.radians(deg)
    return (x * math.cos(t) + y * math.sin(t), -x * math.sin(t) + y * math.cos(t))


def flip_layer(l):
    if l.startswith('F.'):
        return 'B.' + l[2:]
    if l.startswith('B.'):
        return 'F.' + l[2:]
    if l == '*.Cu' or l == '*.Mask':
        return l
    return l


def A(x, y):
    return (round(ORIGIN[0] + x, 4), round(ORIGIN[1] + y, 4))


PADPOS = {}   # 'REF.PAD' -> board-frame (x, y)


def load_fp(name):
    return parse(open(os.path.join(FP_DIR, name + '.kicad_mod')).read())


def place(ref, fpname, x, y, r, side, value, lcsc, padnets):
    src = load_fp(fpname)
    fp = [Sym('footprint'), 'coolant-sense:' + fpname]
    bottom = side == 'B'
    fp.append([Sym('layer'), 'B.Cu' if bottom else 'F.Cu'])
    fp.append([Sym('uuid'), uid()])
    ax, ay = A(x, y)
    fp.append([Sym('at'), ax, ay, float(r)] if r else [Sym('at'), ax, ay])
    for item in src[2:]:
        if not isinstance(item, list):
            continue
        k = item[0]
        if k in ('version', 'generator', 'generator_version', 'layer', 'uuid', 'tedit', 'embedded_fonts'):
            continue
        it = copy.deepcopy(item)
        if ref in ('J1', 'J3') and k in ('fp_line', 'fp_rect', 'fp_poly') and first(it, 'layer')[1] == 'F.SilkS':
            continue   # connector outlines hang off the board edges; drop them
        if k == 'property':
            if it[1] == 'Reference':
                it[2] = ref
            elif it[1] == 'Value':
                it[2] = value
            # keep reference/value off the copper-side silk: move to fab
            if it[1] in ('Reference', 'Value'):
                lay = first(it, 'layer')
                if lay:
                    lay[1] = 'F.Fab'   # flipped to B.Fab below for bottom parts
        if k in ('fp_text', 'property'):
            at = first(it, 'at')
            if at is not None:
                if bottom and len(at) > 2:
                    at[2] = -float(at[2])
                ang = float(at[3]) if len(at) > 3 else 0.0
                tot = (ang + r) % 360
                while len(at) > 3:
                    at.pop()
                if tot:
                    at.append(float(tot))
        if bottom:
            _flip(it)
        if k == 'pad':
            num = str(it[1])
            if num in padnets:
                net = padnets[num]
                it.append([Sym('net'), NID[net], net])
            at = first(it, 'at')
            px, py = float(at[1]), float(at[2])
            ang = float(at[3]) if len(at) > 3 else 0.0
            tot = (ang + r) % 360
            while len(at) > 3:
                at.pop()
            if tot:
                at.append(float(tot))
            lx, ly = (px, py)
            dx, dy = rot(lx, ly, r)
            key = f'{ref}.{num}'
            if num and key not in PADPOS:
                PADPOS[key] = (round(x + dx, 4), round(y + dy, 4))
        fp.append(it)
    if lcsc:
        fp.append([Sym('property'), 'LCSC', lcsc, [Sym('at'), 0.0, 0.0, 0.0],
                   [Sym('layer'), 'B.Fab' if bottom else 'F.Fab'], [Sym('hide'), Sym('yes')],
                   [Sym('uuid'), uid()],
                   [Sym('effects'), [Sym('font'), [Sym('size'), 1.0, 1.0], [Sym('thickness'), 0.15]]]])
    if not lcsc:
        attr = first(fp, 'attr')
        if attr is None:
            fp.append([Sym('attr'), Sym('smd'), Sym('exclude_from_pos_files'), Sym('exclude_from_bom')])
        else:
            for a in ('exclude_from_pos_files', 'exclude_from_bom'):
                if a not in attr:
                    attr.append(Sym(a))
    return fp


def _flip(node):
    """Mirror a footprint child to the bottom side (local y negated, layers swapped)."""
    if not isinstance(node, list):
        return
    if node and node[0] in ('layer',) and len(node) > 1:
        node[1] = flip_layer(node[1])
    if node and node[0] == 'layers':
        for i in range(1, len(node)):
            node[i] = flip_layer(node[i])
    if node and node[0] in ('start', 'end', 'center', 'mid', 'xy') and len(node) > 2:
        node[2] = -float(node[2])
    if node and node[0] == 'at' and len(node) > 2 and node is not None:
        node[2] = -float(node[2])
    if node and node[0] == 'effects':
        j = first(node, 'justify')
        if j is None:
            node.append([Sym('justify'), Sym('mirror')])
        elif Sym('mirror') not in j:
            j.append(Sym('mirror'))
    for c in node:
        if isinstance(c, list):
            _flip(c)


def resolve(p):
    if isinstance(p, str):
        return PADPOS[p]
    return p


def seg(a, b, w, layer, net):
    (x1, y1), (x2, y2) = A(*a), A(*b)
    return [Sym('segment'), [Sym('start'), x1, y1], [Sym('end'), x2, y2], [Sym('width'), w],
            [Sym('locked'), Sym('yes')], [Sym('layer'), layer], [Sym('net'), NID[net]], [Sym('uuid'), uid()]]


def via(x, y, net):
    ax, ay = A(x, y)
    return [Sym('via'), [Sym('at'), ax, ay], [Sym('size'), VIA[0]], [Sym('drill'), VIA[1]],
            [Sym('locked'), Sym('yes')], [Sym('layers'), 'F.Cu', 'B.Cu'], [Sym('net'), NID[net]], [Sym('uuid'), uid()]]


def zone(layer):
    m = 0.0
    pts = [A(X_START, Y0 + m), A(BOARD_L - m, Y0 + m), A(BOARD_L - m, Y1 - m), A(X_START, Y1 - m)]
    return [Sym('zone'), [Sym('net'), NID['GND']], [Sym('net_name'), 'GND'], [Sym('layer'), layer],
            [Sym('uuid'), uid()], [Sym('hatch'), Sym('edge'), 0.5],
            [Sym('connect_pads'), Sym('thru_hole_only'), [Sym('clearance'), 0.25]],
            [Sym('min_thickness'), 0.2], [Sym('filled_areas_thickness'), Sym('no')],
            [Sym('fill'), Sym('yes'), [Sym('thermal_gap'), 0.3], [Sym('thermal_bridge_width'), 0.35]],
            [Sym('polygon'), [Sym('pts')] + [[Sym('xy'), x, y] for x, y in pts]]]


def text(t, x, y, layer, size, r):
    ax, ay = A(x, y)
    eff = [Sym('effects'), [Sym('font'), [Sym('size'), size, size], [Sym('thickness'), round(size * 0.15, 3)]]]
    if layer.startswith('B.'):
        eff.append([Sym('justify'), Sym('mirror')])
    at = [Sym('at'), ax, ay] + ([float(r)] if r else [])
    return [Sym('gr_text'), t, at, [Sym('layer'), layer], [Sym('uuid'), uid()], eff]


def main():
    tmpl = parse(open(os.path.join(ROOT, 'lib', 'tmpl', 'base.kicad_pcb')).read())
    board = [Sym('kicad_pcb')]
    for k in ('version', 'generator', 'generator_version', 'general', 'paper', 'layers', 'setup'):
        board.append(copy.deepcopy(first(tmpl, k)))
    # board-level plot settings: gerbers into fab/gerbers
    setup = first(board, 'setup')
    for lay in find(first(setup, 'stackup'), 'layer'):
        if lay[1] in ('F.Mask', 'B.Mask'):
            first(lay, 'color')[1] = 'White'
        if lay[1] in ('F.SilkS', 'B.SilkS'):
            lay.append([Sym('color'), 'Black'])
    pp = first(setup, 'pcbplotparams')
    first(pp, 'outputdirectory')[1] = 'fab/gerbers/'
    for i, n in enumerate(NETS):
        board.append([Sym('net'), i, n])
    for p in PARTS:
        board.append(place(*p))
    # outline
    x0, y0 = A(X_START, Y0)
    x1, y1 = A(BOARD_L, Y1)
    board.append([Sym('gr_rect'), [Sym('start'), x0, y0], [Sym('end'), x1, y1],
                  [Sym('stroke'), [Sym('width'), 0.1], [Sym('type'), Sym('default')]],
                  [Sym('fill'), Sym('no')], [Sym('layer'), 'Edge.Cuts'], [Sym('uuid'), uid()]])
    for net, layer, w, pts in ROUTES:
        pts = [resolve(p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            board.append(seg(a, b, w, layer, net))
    for x, y, n in VIAS:
        board.append(via(x, y, n))
    for t in SILK:
        board.append(text(*t))
    if '--no-zones' not in sys.argv:
        board.append(zone('F.Cu'))
        board.append(zone('B.Cu'))
    open(OUT, 'w').write(dump(board) + '\n')

    # project file with JLC-friendly rules
    pro = json.load(open(os.path.join(ROOT, 'lib', 'tmpl', 'template.kicad_pro')))
    pro['meta']['filename'] = 'coolant-sense.kicad_pro'
    r = pro['board']['design_settings']['rules']
    r.update({'min_clearance': 0.15, 'min_track_width': 0.15, 'min_via_diameter': 0.5,
              'min_through_hole_diameter': 0.3, 'min_via_annular_width': 0.1,
              'min_copper_edge_clearance': 0.3, 'min_hole_to_hole': 0.25, 'min_hole_clearance': 0.2,
              'min_silk_clearance': 0.0, 'min_text_height': 0.7, 'min_text_thickness': 0.08})
    pro['board']['design_settings'].setdefault('rule_severities', {})['lib_footprint_mismatch'] = 'ignore'
    cls = pro['net_settings']['classes'][0]
    cls.update({'clearance': 0.15, 'track_width': 0.2, 'via_diameter': VIA[0], 'via_drill': VIA[1]})
    pro['net_settings']['classes'] = [cls]
    json.dump(pro, open(os.path.join(ROOT, 'coolant-sense.kicad_pro'), 'w'), indent=2)

    # pad position dump for checking
    with open(os.path.join(ROOT, 'build-padpos.txt'), 'w') as f:
        for k in sorted(PADPOS):
            f.write('%-8s %8.3f %8.3f\n' % (k, *PADPOS[k]))
    print('wrote', OUT, len(PADPOS), 'pads')


def add_zones():
    """Re-add the two GND pours to a board that has been through pcbnew/Freerouting."""
    b = parse(open(OUT).read())
    b = [e for e in b if not (isinstance(e, list) and e and e[0] == 'zone')]
    b.append(zone('F.Cu'))
    b.append(zone('B.Cu'))
    open(OUT, 'w').write(dump(b) + '\n')
    print('zones added to', OUT)


if __name__ == '__main__':
    if '--add-zones' in sys.argv:
        add_zones()
    else:
        main()
