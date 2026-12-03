#!/usr/bin/env python3
"""Draw docs/schematic.svg for Coolant Sense v1.

The board was generated straight to a PCB (tools/gen_board.py), so there is no KiCad schematic.
This draws one by hand-placed symbols and net labels. Every connection is checked against
gen_board.PARTS at the end, so the drawing can't silently drift from the board.
"""
import os, sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = sys.argv[:1]
import gen_board  # noqa: E402

W, H = 1680, 1060
INK, DIM, NET, PWR, BOX = '#1a1a1a', '#666666', '#7a1fff', '#c2185b', '#9e9e9e'
out = []
drawn = {}          # (ref, pin) -> net, filled in as symbols are drawn; checked at the end


def el(s):
    out.append(s)


def line(*pts, c=INK, w=1.6):
    el('<polyline fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round" points="%s"/>'
       % (c, w, ' '.join('%g,%g' % p for p in pts)))


def text(x, y, s, size=13, anchor='start', c=INK, weight='normal', mono=False):
    fam = 'DejaVu Sans Mono, Consolas, monospace' if mono else 'DejaVu Sans, Arial, sans-serif'
    el('<text x="%g" y="%g" font-family="%s" font-size="%s" text-anchor="%s" fill="%s" font-weight="%s">%s</text>'
       % (x, y, fam, size, anchor, c, weight, escape(s)))


def dot(x, y):
    el('<circle cx="%g" cy="%g" r="3.2" fill="%s"/>' % (x, y, INK))


def rect(x, y, w, h, c=INK, fill='none', dash=None, r=0, sw=1.6):
    el('<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s" stroke="%s" stroke-width="%s"%s/>'
       % (x, y, w, h, r, fill, c, sw, ' stroke-dasharray="%s"' % dash if dash else ''))


def gnd(x, y):
    line((x, y), (x, y + 8))
    line((x - 10, y + 8), (x + 10, y + 8), w=2)
    line((x - 6, y + 12), (x + 6, y + 12), w=1.8)
    line((x - 2.5, y + 16), (x + 2.5, y + 16), w=1.6)


def pwr(x, y, name):
    line((x, y), (x, y - 10))
    line((x - 9, y - 10), (x + 9, y - 10), c=PWR, w=2.2)
    text(x, y - 15, name, 12, 'middle', PWR, 'bold')


def label(x, y, name, side='right'):
    """Net label flag attached at (x, y), pointing away on `side`."""
    tw = 7.6 * len(name) + 10
    if side == 'right':
        pts = [(x, y), (x + 6, y - 9), (x + 6 + tw, y - 9), (x + 6 + tw, y + 9), (x + 6, y + 9), (x, y)]
        tx, anchor = x + 10, 'start'
    else:
        pts = [(x, y), (x - 6, y - 9), (x - 6 - tw, y - 9), (x - 6 - tw, y + 9), (x - 6, y + 9), (x, y)]
        tx, anchor = x - 10, 'end'
    el('<polygon fill="#f3ecff" stroke="%s" stroke-width="1.2" points="%s"/>'
       % (NET, ' '.join('%g,%g' % p for p in pts)))
    text(tx, y + 4.5, name, 12, anchor, NET, 'bold', mono=True)


def two(kind, a, b, ref, val, pins=('1', '2'), nets=None, tside='right'):
    """Two-terminal part from point a (pin pins[0]) to b (pin pins[1]); horizontal or vertical."""
    (x1, y1), (x2, y2) = a, b
    vert = x1 == x2
    L = abs(y2 - y1) if vert else abs(x2 - x1)
    s = 1 if (y2 > y1 if vert else x2 > x1) else -1
    body = 34 if kind in ('R', 'NTC') else 14 if kind == 'C' else 22
    lead = (L - body) / 2

    def P(u, v):                    # u along the part from a, v across
        return (x1 + v, y1 + s * u) if vert else (x1 + s * u, y1 + v)
    line(P(0, 0), P(lead, 0))
    line(P(L - lead, 0), P(L, 0))
    if kind in ('R', 'NTC'):
        el('<polygon fill="white" stroke="%s" stroke-width="1.6" points="%s"/>' % (INK, ' '.join(
            '%g,%g' % P(u, v) for u, v in ((lead, -7), (lead + body, -7), (lead + body, 7), (lead, 7)))))
        if kind == 'NTC':
            line(P(lead - 6, 12), P(lead + 8, 12), P(lead + body + 6, -12), w=1.3)
    elif kind == 'C':
        line(P(lead, -12), P(lead, 12), w=2.4)
        line(P(lead + body, -12), P(lead + body, 12), w=2.4)
    elif kind in ('D', 'LED'):     # anode at a, cathode at b
        el('<polygon fill="white" stroke="%s" stroke-width="1.6" points="%s"/>' % (INK, ' '.join(
            '%g,%g' % P(u, v) for u, v in ((lead, -10), (lead, 10), (lead + body, 0)))))
        line(P(lead + body, -10), P(lead + body, 10), w=2.2)
        if kind == 'LED':
            for o in (0, 8):
                line(P(lead + 6 + o, -13), P(lead + 13 + o, -22), w=1.2)
                line(P(lead + 13 + o, -22), P(lead + 9 + o, -21), w=1.2)
    elif kind == 'SW':
        dot(*P(lead, 0)); dot(*P(lead + body, 0))
        line(P(lead, 0), P(lead + body - 2, -11), w=1.8)
        line(P(lead + body / 2 - 1, -6), P(lead + body / 2 - 1, -16), w=1.2)
        line(P(lead + body / 2 - 7, -16), P(lead + body / 2 + 5, -16), w=1.6)
    cx, cy = P(L / 2, 0)
    if vert:
        ax = cx + (16 if tside == 'right' else -16)
        anc = 'start' if tside == 'right' else 'end'
        text(ax, cy - 3, ref, 12.5, anc, INK, 'bold')
        text(ax, cy + 12, val, 11.5, anc, DIM)
    else:
        oy = -17 if tside != 'below' else 30
        text(cx, cy + oy - 12, ref, 12.5, 'middle', INK, 'bold')
        text(cx, cy + oy + 1, val, 11.5, 'middle', DIM)
    if nets:
        drawn[(ref, pins[0])] = nets[0]
        drawn[(ref, pins[1])] = nets[1]


def section(x, y, w, h, title):
    rect(x, y, w, h, BOX, dash='6 5', r=10, sw=1.2)
    el('<rect x="%g" y="%g" width="%g" height="22" fill="white"/>' % (x + 14, y - 11, 7.8 * len(title) + 16))
    text(x + 22, y + 5, title, 14, 'start', INK, 'bold')


el('<rect width="%d" height="%d" fill="white"/>' % (W, H))
text(40, 44, 'Coolant Sense v1', 26, 'start', INK, 'bold')
text(290, 44, 'schematic, drawn from the board netlist (tools/gen_board.py); purple flags are net labels', 14, 'start', DIM)
text(W - 40, 44, '(c) 2026 MulletBoy, CERN-OHL-P-2.0', 13, 'end', DIM)

# ------------------------------------------------------------------ USB and power
section(30, 80, 575, 520, 'USB 2.0 header and 3.3 V supply')
# J1 motherboard socket
jx, jy = 70, 140
rect(jx, jy, 150, 220, INK, '#fafafa')
text(jx + 75, jy - 26, 'J1', 13, 'middle', INK, 'bold')
text(jx + 75, jy - 10, 'A2541HWR-2x5P, 2x5 2.54 mm socket', 10.5, 'middle', DIM)
rows = [('1', 'VBUS', 'VBUS'), ('3', 'D-', 'USB_DN'), ('5', 'D+', 'USB_DP'), ('7', 'GND', 'GND'), ('8', 'GND', 'GND'),
        ('2, 4, 6', 'port 2 (unused)', None), ('9', 'key (no pin)', None), ('10', 'n/c', None)]
for i, (pn, nm, net) in enumerate(rows):
    y = jy + 22 + i * 25
    text(jx + 10, y + 4, pn, 11.5, 'start', DIM, mono=True)
    text(jx + 140, y + 4, nm, 11.5, 'end', INK if net else DIM)
    if net:
        for p in pn.split(', '):
            drawn[('J1', p)] = net
        line((jx + 150, y), (jx + 185, y))
        if net == 'GND':
            line((jx + 185, y), (jx + 205, y)); gnd(jx + 205, y)
        else:
            label(jx + 185, y, net)
text(jx, jy + 245, 'Plugs onto the motherboard\'s 9-pin USB 2.0', 11, 'start', DIM)
text(jx, jy + 260, 'header (port 1 of 2). Hole 9 is blocked as the key.', 11, 'start', DIM)

# U2 ESD
ux, uy = 430, 130
rect(ux, uy, 100, 110, INK, '#fafafa')
text(ux + 50, uy - 22, 'U2', 13, 'middle', INK, 'bold')
text(ux + 50, uy - 8, 'USBLC6-2SC6 (ESD)', 10.5, 'middle', DIM)
for pn, nm, y, net, side in (('1', 'I/O1', 25, 'USB_DN', 'l'), ('6', 'I/O1', 25, 'USB_DN', 'r'),
                             ('3', 'I/O2', 60, 'USB_DP', 'l'), ('4', 'I/O2', 60, 'USB_DP', 'r'),
                             ('5', 'VBUS', 92, 'VBUS', 'r'), ('2', 'GND', 92, 'GND', 'l')):
    yy = uy + y
    if side == 'l':
        line((ux, yy), (ux - 25, yy)); text(ux + 6, yy + 4, nm, 10.5); text(ux - 4, yy - 4, pn, 10, 'end', DIM)
        if net == 'GND':
            line((ux - 25, yy), (ux - 35, yy)); gnd(ux - 35, yy)
        else:
            label(ux - 25, yy, net, 'left')
    else:
        line((ux + 100, yy), (ux + 115, yy)); text(ux + 94, yy + 4, nm, 10.5, 'end'); text(ux + 104, yy - 4, pn, 10, 'start', DIM)
        if pn == '6' or pn == '4':
            pass
        else:
            label(ux + 115, yy, net)
    drawn[('U2', pn)] = net
text(ux + 50, uy + 128, 'pins 1-6 and 3-4 pass through', 10, 'middle', DIM)

# U3 LDO + caps
lx, ly = 330, 420
rect(lx, ly, 110, 70, INK, '#fafafa')
text(lx + 55, ly - 22, 'U3', 13, 'middle', INK, 'bold')
text(lx + 55, ly - 8, 'XC6206P332MR (3.3 V LDO)', 10.5, 'middle', DIM)
line((lx, ly + 25), (lx - 70, ly + 25)); text(lx + 6, ly + 29, 'IN', 10.5); text(lx - 4, ly + 21, '3', 10, 'end', DIM)
line((lx + 110, ly + 25), (lx + 190, ly + 25)); text(lx + 104, ly + 29, 'OUT', 10.5, 'end'); text(lx + 114, ly + 21, '2', 10, 'start', DIM)
line((lx + 55, ly + 70), (lx + 55, ly + 85)); gnd(lx + 55, ly + 85); text(lx + 59, ly + 66, 'GND', 10.5, 'middle'); text(lx + 62, ly + 82, '1', 10, 'start', DIM)
drawn.update({('U3', '3'): 'VBUS', ('U3', '2'): '3V3', ('U3', '1'): 'GND'})
pwr(lx - 70, ly + 25, 'VBUS'); dot(lx - 40, ly + 25)
two('C', (lx - 40, ly + 25), (lx - 40, ly + 95), 'C2', '1 µF', ('2', '1'), ('VBUS', 'GND'), 'left'); gnd(lx - 40, ly + 95)
pwr(lx + 190, ly + 25, '3V3'); dot(lx + 150, ly + 25)
two('C', (lx + 150, ly + 25), (lx + 150, ly + 95), 'C3', '4.7 µF', ('2', '1'), ('3V3', 'GND'), 'right'); gnd(lx + 150, ly + 95)
text(60, 580, 'VBUS comes from the motherboard header, so the board runs on 5 V standby whenever the PSU is on.', 11, 'start', DIM)

# ------------------------------------------------------------------ MCU
section(620, 80, 520, 950, 'Microcontroller')
mx, my, mw = 760, 140, 230
pin_l = [('1', 'PB8 / BOOT0', 'BOOT0'), ('2', 'PF0', 'LED'), ('3', 'PF1', None), ('4', 'NRST', 'NRST'),
         ('5', 'VDDA', '3V3'), ('6', 'PA0', None), ('7', 'PA1  ADC1', 'NTC_ADC'), ('8', 'PA2  TIM2_CH3', 'TACH'),
         ('9', 'PA3  ADC3', 'V5_ADC'), ('10', 'PA4  ADC4', 'T1_ADC')]
pin_r = [('20', 'PA14  SWCLK', 'SWCLK'), ('19', 'PA13  SWDIO', 'SWDIO'), ('18', 'PA12 (PA10)  USB D+', 'USB_DP'),
         ('17', 'PA11 (PA9)  USB D-', 'USB_DN'), ('16', 'VDD', '3V3'), ('15', 'VSS', 'GND'), ('14', 'PB1', None),
         ('13', 'PA7', None), ('12', 'PA6', 'EXP2'), ('11', 'PA5', 'EXP1')]
mh = 30 * 10 + 20
rect(mx, my, mw, mh, INK, '#fafafa')
text(mx + mw / 2, my - 22, 'U1', 13, 'middle', INK, 'bold')
text(mx + mw / 2, my - 8, 'STM32F042F6P6 (TSSOP-20)', 10.5, 'middle', DIM)
for i, (pn, nm, net) in enumerate(pin_l):
    y = my + 25 + i * 30
    line((mx, y), (mx - 28, y)); text(mx + 7, y + 4, nm, 10.5); text(mx - 4, y - 4, pn, 10, 'end', DIM)
    if net is None:
        text(mx - 32, y + 4, 'x', 13, 'end', DIM)
    elif net in ('3V3',):
        line((mx - 28, y), (mx - 40, y)); pwr(mx - 40, y, '3V3') if False else label(mx - 28, y, net, 'left')
    else:
        label(mx - 28, y, net, 'left')
    if net:
        drawn[('U1', pn)] = net
for i, (pn, nm, net) in enumerate(pin_r):
    y = my + 25 + i * 30
    line((mx + mw, y), (mx + mw + 28, y)); text(mx + mw - 7, y + 4, nm, 10.5, 'end'); text(mx + mw + 4, y - 4, pn, 10, 'start', DIM)
    if net is None:
        text(mx + mw + 32, y + 4, 'x', 13, 'start', DIM)
    elif net == 'GND':
        line((mx + mw + 28, y), (mx + mw + 40, y)); gnd(mx + mw + 40, y)
    else:
        label(mx + mw + 28, y, net)
    if net:
        drawn[('U1', pn)] = net
text(mx - 100, my + mh + 22, 'USB on PA11/PA12 via the pin remap (SYSCFG PA11_PA12_RMP).', 10.5, 'start', DIM)
text(mx - 100, my + mh + 37, 'Clock: HSI48 + CRS, no crystal. x = not connected. PA2 uses its internal pull-up.', 10.5, 'start', DIM)

# decoupling and reset
by = 545
for i, (ref, val, pins) in enumerate((('C4', '100 nF', ('1', '2')), ('C5', '1 µF (VDDA)', ('1', '2')))):
    x = 680 + i * 100
    pwr(x, by, '3V3'); two('C', (x, by), (x, by + 70), ref, val, pins, ('3V3', 'GND')); gnd(x, by + 70)
x = 900
label(x, by, 'NRST', 'left') if False else None
line((x, by - 10), (x, by)); label(x, by - 10, 'NRST', 'right')
two('C', (x, by), (x, by + 70), 'C7', '100 nF', ('1', '2'), ('NRST', 'GND')); gnd(x, by + 70)
text(680, by + 115, 'Decoupling, VDDA filter, reset cap', 11, 'start', DIM)

# BOOT
bx, byy = 680, 720
pwr(bx, byy, '3V3')
two('SW', (bx, byy), (bx, byy + 70), 'SW1', 'BOOT button', ('2', '1'), ('3V3', 'BOOT0'))
dot(bx, byy + 70); line((bx, byy + 70), (bx + 40, byy + 70)); label(bx + 40, byy + 70, 'BOOT0')
two('R', (bx, byy + 70), (bx, byy + 140), 'R4', '10k', ('1', '2'), ('BOOT0', 'GND'), 'left'); gnd(bx, byy + 140)
text(bx - 40, byy + 185, 'Hold BOOT while plugging in = ROM bootloader (DFU).', 10.5, 'start', DIM)
text(bx - 40, byy + 199, 'While running, firmware reads PB8 as a button.', 10.5, 'start', DIM)

# LED
ex, ey = 930, 720
line((ex, ey - 10), (ex, ey)); label(ex, ey - 10, 'LED', 'right')
two('R', (ex, ey), (ex, ey + 60), 'R11', '1k', ('1', '2'), ('LED', 'LED_A'))
two('LED', (ex, ey + 60), (ex, ey + 130), 'D2', 'red 0603', ('2', '1'), ('LED_A', 'GND')); gnd(ex, ey + 130)
text(ex - 20, ey + 185, 'Status LED (lit only for faults)', 10.5, 'start', DIM)

# SWD + expansion pads
px, py = 660, 990
text(px, py - 22, 'Bottom pads', 12, 'start', INK, 'bold')
for i, (ref, net) in enumerate((('TP1', 'SWDIO'), ('TP2', 'SWCLK'), ('TP3', 'GND'), ('TP4', '3V3'),
                                ('XP1', '3V3'), ('XP2', 'GND'), ('XP3', 'EXP2'), ('XP4', 'EXP1'))):
    x = px + i * 58
    el('<circle cx="%g" cy="%g" r="6" fill="#ffd54f" stroke="%s" stroke-width="1.4"/>' % (x, py, INK))
    text(x, py + 22, ref, 10.5, 'middle', INK, 'bold')
    text(x, py + 36, {'EXP1': 'PA5', 'EXP2': 'PA6'}.get(net, net), 10, 'middle', NET, mono=True)
    drawn[(ref, '1')] = net
text(px + 4 * 58 - 29, py - 22, '', 10)
text(px + 230, py - 22, '(TP = SWD test points, XP = expansion)', 10.5, 'start', DIM)

# ------------------------------------------------------------------ sensors
section(1170, 80, 480, 950, 'Sensor inputs (from the PowerBoard)')
jx, jy = 1210, 140
rect(jx, jy, 120, 120, INK, '#fafafa')
text(jx + 60, jy - 22, 'J3', 13, 'middle', INK, 'bold')
text(jx + 60, jy - 8, 'A2541WR-2x2P, right-angle', 10.5, 'middle', DIM)
for i, (pn, nm, net, pb) in enumerate((('1', 'T1', 'T1_IN', 'PB pin 6 T1'), ('2', '5V', 'V5_IN', 'PB pin 3 5V'),
                                       ('3', 'GND', 'SENSE_GND', 'PB pin 1 GND'), ('4', 'RPM', 'TACH_IN', 'PB pin 10 P1R'))):
    y = jy + 22 + i * 26
    text(jx + 8, y + 4, pn, 11, 'start', DIM, mono=True); text(jx + 112, y + 4, nm, 11.5, 'end')
    line((jx + 120, y), (jx + 150, y)); label(jx + 150, y, net)
    drawn[('J3', pn)] = net
text(jx, jy + 145, 'Cable to the PowerBoard\'s 12-pin FanGuardian header:', 10.5, 'start', DIM)
text(jx, jy + 160, 'J3 1 → pin 6 (T1), 2 → pin 3 (5V), 3 → pin 1 (GND), 4 → pin 10 (P1R).', 10.5, 'start', DIM)


def divider(x, y, src, mid, r_top, r_bot, c, adc, note):
    label(x, y, src, 'left')
    two('R', (x, y), (x + 120, y), r_top[0], r_top[1], ('2', '1'), (src, mid))
    dot(x + 120, y); line((x + 120, y), (x + 190, y)); dot(x + 190, y); line((x + 190, y), (x + 220, y))
    label(x + 220, y, mid)
    text(x + 232, y + 26, '→ ' + adc, 11, 'start', NET, 'bold', mono=True)
    two('R', (x + 120, y), (x + 120, y + 80), r_bot[0], r_bot[1], ('1', '2'), (mid, 'GND'), 'left'); gnd(x + 120, y + 80)
    two('C', (x + 190, y), (x + 190, y + 80), c, '100 nF', ('1', '2'), (mid, 'GND')); gnd(x + 190, y + 80)
    text(x - 10, y + 114, note, 10.5, 'start', DIM)


divider(1260, 370, 'T1_IN', 'T1_ADC', ('R1', '330k 1%'), ('R2', '470k 1%'), 'C1', 'PA4',
        'T1: PowerBoard 10k pull-up to 5 V + 10k B3950 NTC.')
divider(1260, 535, 'V5_IN', 'V5_ADC', ('R5', '330k 1%'), ('R6', '470k 1%'), 'C8', 'PA3',
        'PowerBoard 5 V, same divider: T1 is read ratiometrically.')

# tach
tx, ty = 1260, 750
label(tx, ty, 'TACH_IN', 'left')
two('R', (tx, ty), (tx + 120, ty), 'R8', '4.7k', ('2', '1'), ('TACH_IN', 'TACH'))
dot(tx + 120, ty); line((tx + 120, ty), (tx + 220, ty)); label(tx + 220, ty, 'TACH')
two('D', (tx + 120, ty), (tx + 120, ty - 70), 'D3', '1N5819WS', ('2', '1'), ('TACH', '3V3'), 'right')
pwr(tx + 120, ty - 70, '3V3')
text(tx - 10, ty + 40, 'Pump tach: clamp keeps PA2 safe for 3.3-12 V pull-ups.', 10.5, 'start', DIM)

# sense GND
sx, sy = 1260, 850
label(sx, sy, 'SENSE_GND', 'left')
two('R', (sx, sy), (sx + 120, sy), 'R3', '4.7k', ('2', '1'), ('SENSE_GND', 'GND'))
line((sx + 120, sy), (sx + 140, sy)); gnd(sx + 140, sy)
text(sx - 10, sy + 40, 'Limits current on a miswired GND.', 10.5, 'start', DIM)

# air NTC
ax_, ay = 1540, 830
pwr(ax_, ay, '3V3')
two('R', (ax_, ay), (ax_, ay + 60), 'R10', '10k 1%', ('2', '1'), ('3V3', 'NTC_ADC'), 'left')
dot(ax_, ay + 60); line((ax_, ay + 60), (ax_ + 30, ay + 60)); label(ax_ + 30, ay + 60, 'NTC_ADC')
two('NTC', (ax_, ay + 60), (ax_, ay + 120), 'RT1', '10k B3380', ('1', '2'), ('NTC_ADC', 'GND'), 'left'); gnd(ax_, ay + 120)
text(1250, ay + 130, 'On-board air temperature (NTC)', 10.5, 'start', DIM)

# ------------------------------------------------------------------ check against the board netlist
board = {}
for p in gen_board.PARTS:
    for pin, net in p[-1].items():
        board[(p[0], pin)] = net

# ...and the generator's netlist against the routed board file, which is what gets fabricated
from sexp import parse, find, first  # noqa: E402
pcb = parse(open(os.path.join(HERE, '..', 'coolant-sense.kicad_pcb')).read())
routed = {}
for fp in find(pcb, 'footprint'):
    ref = next(str(pr[2]) for pr in find(fp, 'property') if str(pr[1]) == 'Reference')
    for pad in find(fp, 'pad'):
        net = first(pad, 'net')
        if net is not None and str(net[2]):
            routed[(ref, str(pad[1]))] = str(net[2])
if routed != {k: v for k, v in board.items()}:
    diff = sorted(set(routed.items()) ^ set(board.items()))
    sys.exit('gen_board.PARTS does not match coolant-sense.kicad_pcb: %s' % diff[:10])
missing = sorted(set(board) - set(drawn))
wrong = sorted(k for k in set(board) & set(drawn) if board[k] != drawn[k])
extra = sorted(set(drawn) - set(board))
if missing or wrong or extra:
    sys.exit('schematic does not match the board:\n missing %s\n wrong %s\n extra %s'
             % (missing, [(k, drawn[k], board[k]) for k in wrong], extra))

os.makedirs(os.path.join(HERE, '..', 'docs'), exist_ok=True)
svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">\n' % (W, H, W, H)
       + '\n'.join(out) + '\n</svg>\n')
open(os.path.join(HERE, '..', 'docs', 'schematic.svg'), 'w').write(svg)
print('docs/schematic.svg written; %d pins match the board netlist' % len(board))
