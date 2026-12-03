# Coolant Sense v1

A tiny open-hardware USB board that reads the **coolant temperature sensor** connected to a
**Singularity Computers Spectre 4 PowerBoard** and reports it to the PC. It plugs straight
into a spare **motherboard USB 2.0 (9-pin) header**, so there is no cable to the back of the
case, and talks to the PowerBoard through four wires on the PowerBoard's 12-pin FanGuardian
header.

> **Unofficial.** This project is not made, endorsed or supported by Singularity Computers.
> "Singularity Computers", "Spectre" and "FanGuardian" are their names, used here only to say
> what the board connects to. Use it at your own risk.

![Top](renders/top.png)

| What it reads | How |
|---|---|
| **Coolant temperature** | The PowerBoard's T1 input: its own 10k pull-up to 5 V plus your 10k (B 3950) coolant NTC. The board measures that node and the PowerBoard's 5 V on matched dividers, so the reading is **ratiometric**: no calibration step. The 1 % divider resistors set the remaining error (worst case about ±0.7 °C at 28 °C). |
| **Air temperature** | A 10k NTC on the board itself (reads the air around the board, ~1 °C warm). |
| **PowerBoard 5 V** | Reported as a reading, and used for the ratiometric T1 measurement. |
| **Pump speed** | The PowerBoard's P1R tach output. **Untested:** on the author's PowerBoard, P1R sat at a steady ~4.6 V with no pulses while the pump ran on PUMP-1-OUT, so this input has never seen a real signal. The circuit and firmware are in place if your PowerBoard does drive it. |

Size: 13 × 32.7 mm PCB, 40.7 mm overall with the socket overhang. It is no wider than the
9-pin header, so the neighbouring header stays usable.

## Status

- **v1 built and in daily use** (assembled by JLCPCB). Coolant, air and 5 V read sensibly: coolant
  ~28 °C at idle, air within a few degrees of the motherboard's nearby sensors, 5 V at 5.01 V.
- Pump speed: see above.
- The files here are exactly the board that was built and tested, except the bottom silkscreen
  text (renamed for publication).

## Repository

| Path | What |
|---|---|
| `docs/schematic.svg` / `.pdf` | Schematic. `tools/draw_schematic.py` draws the SVG and checks every pin against the netlist and the routed board; the PDF is a rendered image of the SVG |
| `docs/cable.svg` | The 4-wire cable from the PowerBoard header to J3 |
| `coolant-sense.kicad_pcb` / `.kicad_pro` | The routed KiCad 9 board: **the source of truth** for fabrication |
| `fab/` | Ready to order: `coolant-sense-gerbers.zip`, `jlc-bom.csv`, `jlc-cpl.csv`, STEP model, DRC report (0 errors) |
| `renders/` | Top, bottom, side and 3D renders |
| `firmware/` | STM32F042 firmware (TinyUSB), `sense-tool.py` for Linux, a udev rule |
| `tools/` | Board generator and fab-output scripts (see Building the PCB) |
| `lib/` | The KiCad stock footprints and 3D models the board uses |

## Hardware

![Schematic](docs/schematic.svg)

| Ref | Part | LCSC | Job |
|---|---|---|---|
| J1 | CJT A2541HWR-2x5P right-angle 2×5 female, 2.54 mm | C5362476 | Plugs onto the motherboard header: pin 1 (5 V), 3 (D−), 5 (D+), 7/8 (GND). **Block opening 9 by hand** (see Mechanics) |
| U1 | STM32F042F6P6, TSSOP-20 | C2969989 | Crystal-less USB with a ROM DFU bootloader, 12-bit ADC with factory-calibrated reference |
| U2 | USBLC6-2SC6 | C7519 | USB ESD protection |
| U3 | XC6206P332MR | C5446 | 5 V → 3.3 V LDO |
| R1 / R2 / C1 | 330k / 470k (1 %) / 100 nF | C25778 / C25790 / C1525 | **T1** divider (×0.5875) into PA4. Its 800 kΩ load shifts the PowerBoard's own T1 reading by ~0.2 °C; this board's firmware corrects for it |
| R5 / R6 / C8 | same values | same | **PowerBoard 5 V** divider into PA3 |
| R8, D3 | 4.7k, 1N5819WS Schottky | C25900, C191023 | **Pump tach** into PA2 (TIM2_CH3, internal pull-up). D3 clamps the pin, so any PowerBoard pull-up from 3.3 to 12 V is safe |
| R10 / RT1 | 10k 1 % / Murata NCP15XH103F03RC (10k, B 3380) | C25744 / C77131 | **Air temperature** on PA1 |
| R11 / D2 | 1k / red 0603 LED | C11702 / C2286 | **Status LED** on PF0 (lights for faults only, see LED) |
| R3 | 4.7k | C25900 | In series with the sensor GND wire: limits a miswired GND-on-12 V to ~2.5 mA |
| R4, SW1 | 10k, TS-1088R-02026 | C25744, C455280 | **BOOT** button on BOOT0, with its pull-down |
| C2–C5, C7 | 1 µF, 4.7 µF, 100 nF, 1 µF (VDDA), 100 nF (NRST) | basic parts | |
| J3 | CJT A2541WR-2x2P, 2×2 male header, 2.54 mm, right-angle | C239333 | Sensor connector. Its pins point out of the top long edge; the tips stand ~0.7 mm past it |
| XP1–XP4 | bottom pads, 1.5 mm, 2.54 mm pitch | – | **Expansion:** 3V3, GND, PA6, PA5 (ADC and timer capable) |
| TP1–TP4 | bottom pads | – | SWD for a true brick: SWDIO, SWCLK, GND, 3V3 |

### The cable (J3 to the PowerBoard)

![Cable](docs/cable.svg)

Four wires, each with a single female Dupont-style contact at the PowerBoard end (its header is
a female socket strip, so use male pins there) and a 2×2 housing on J3:

| J3 | Wire | PowerBoard 12-pin header |
|---|---|---|
| 1 | T1 | pin 6 (T1) |
| 2 | 5 V | pin 3 (5 V) |
| 3 | GND | pin 1 (GND) |
| 4 | RPM | pin 10 (P1R) |

The PowerBoard's pins are numbered top to bottom: 1 GND, 2 12 V, 3 5 V, 4 3.3 V, 5 ARGB, 6 T1,
7 T2, 8 F1R, 9 F2R, 10 P1R, 11 P2R, 12 GND. **Check the labels on your own PowerBoard.** Never
connect pin 2 (12 V). Every J3 input sits behind a ≥4.7k resistor, so a plug turned the wrong
way round does no damage; the board just reports nothing until it is turned round. The bottom
silkscreen shows the J3 layout as seen from underneath ("hi GND T1 / lo RPM 5V").

### Mechanics

- The board stands straight out of the header like a USB stick. J1 **overhangs the PCB edge by
  8 mm**, so the PCB clears the rim of a shrouded (boxed) header about 9 mm tall.
- **Keying:** the motherboard header has no pin 9, but J1 has all ten openings. Push a cut-off
  male pin into opening 9 (marked **KEY 9** on the silkscreen) and trim it flush, so the board
  can only go on one way.
- Nothing holds the board but J1's pins. Inside a PSU shroud it can rest on the shroud floor.

### LED

| LED | Meaning |
|---|---|
| off | all OK, or the PC is off / USB suspended |
| fast blink, 4 Hz | no PowerBoard 5 V while the PC runs (cable unplugged or 5 V wire off) |
| slow blink, 1 Hz | the T1 coolant sensor reads nothing |
| steady on | the on-board air NTC is faulty (also briefly while entering the bootloader) |

During reset, in the bootloader and on a blank chip the LED is off.

## Ordering the PCB (JLCPCB)

1. Upload `fab/coolant-sense-gerbers.zip`.
2. Board options: 2 layers, 1.6 mm FR-4. The original uses a **white** mask with black silkscreen;
   any colour works. Any surface finish.
3. Turn on **PCB Assembly** (Economic, top side). Allow through-hole assembly (J1 and J3).
4. Upload `fab/jlc-bom.csv` and `fab/jlc-cpl.csv`, and check every line matched its LCSC part.
5. **Check the placement preview before paying:**
   - U1's pin-1 dot at the corner on the LED/BOOT side (compare `renders/top.png`);
   - U2, U3, D2 and D3 per the silkscreen marks;
   - J1's openings facing off the board edge;
   - J3's pins pointing out of the **top long edge** (not off the end of the board).

   The CPL already holds the rotations that looked right in JLC's preview for this board, but
   JLC's engineers once queried J3 anyway: answer with the render, pins to the long edge.

Six extended parts carry loading fees: U1, U2, J1, J3, RT1, SW1. Expect roughly US$50–80
delivered for 5 PCBs with a few assembled (check the live quote).

## Firmware

### USB identity

The firmware identifies as **`1209:0001`** by default, the [pid.codes](https://pid.codes) test ID.
That is fine on your own bench, but it is shared by every test device. A dedicated pid.codes ID
for this project is *to be requested*; when it exists it becomes the default. You can build
with any ID you are entitled to use: `make VID=0x.... PID=0x....`.

Because of that, **Linux has no built-in driver for it**: it shows up as a generic HID device,
and `firmware/sense-tool.py` reads it (see Using it). For convenience the status report
borrows the byte layout of Aquacomputer's D5 Next status report (as documented by the Linux
`aquacomputer_d5next` driver), but no existing driver will bind to this board. **Do not build it
with Aquacomputer's USB IDs**: they are theirs, and the board is not their product.

### Build

Needs `arm-none-eabi-gcc` (newlib not required), `make`, `git`, `curl` and `dfu-util`.

```sh
cd firmware
./fetch_deps.sh        # TinyUSB 0.21.0, ST cmsis-device-f0 v2.3.8, CMSIS 5.9.0 core headers into ext/
make                   # build/sense.bin
```

### Flash (all through the motherboard header)

A blank or freshly assembled board enumerates as `0483:df11` "STM32 BOOTLOADER".

```sh
sudo cp 70-coolant-sense.rules /etc/udev/rules.d/ && sudo udevadm control --reload && sudo udevadm trigger
make flash             # dfu-util -d 0483:df11 -a 0 -s 0x08000000:leave -D build/sense.bin
```

To re-flash later:

- **Normal:** `python3 sense-tool.py dfu`, or hold **BOOT** for 0.2 s while it runs. Either erases
  flash page 0 and resets into the ROM bootloader; then `make flash`.
- **Broken firmware:** hold **BOOT** while the board powers up. Motherboard USB headers usually
  stay powered in soft-off, so switch the PSU off and on, or unplug and replug the board.
- The SWD pads are only for a true brick.

### Using it

```sh
python3 firmware/sense-tool.py read     # coolant, air, 5 V, pump
python3 firmware/sense-tool.py diag     # plus raw ADC values and tach diagnostics
```

### USB protocol

One HID interface (vendor usage page 0xFF00), one interrupt-IN endpoint, three reports:

| ID | Type | Size | Content |
|---|---|---|---|
| 1 | input | 127 bytes | Status, once a second. Big-endian 16-bit words; offsets below count the report ID as byte 0 |
| 2 | feature (set) | 4 bytes | `DFU!` = erase flash page 0 and reset into the ROM bootloader |
| 4 | feature (get) | 32 bytes | Diagnostics, little-endian 16-bit words (see `sense-tool.py`) |

Status report fields. All other bytes are 0.

| Offset | Field | Unit | Notes |
|---|---|---|---|
| 0x03, 0x05 | chip unique ID (part) | – | |
| 0x0D | firmware version | – | |
| 0x37 | (12 V in the D5 Next layout) | – | always 0: not measured |
| 0x39 | PowerBoard 5 V | 0.01 V | 0 when the PowerBoard is off or unplugged |
| 0x3F | air temperature | 0.01 °C | `0x7FFF` = no reading |
| 0x41–0x4D | (unused sensor slots) | – | always `0x7FFF` |
| 0x57 | coolant temperature | 0.01 °C | `0x7FFF` = no reading |
| 0x74 | pump speed | RPM | 0 when stopped or no tach signal |

Temperatures below 0 °C are reported as 0.

## Building the PCB

The board was generated, not drawn: `tools/gen_board.py` holds the parts, placement, nets and
hand-routed critical tracks, and writes a KiCad 9 board. The rest was autorouted with
Freerouting 2.5.0. **`coolant-sense.kicad_pcb` is the routed result and the source of truth.**
Running `gen_board.py` overwrites it with an unrouted board, and Freerouting gives a different
result every run, so only regenerate if you mean to change placement or routing.

Outputs from the committed board (zone fill, DRC, renders, Gerbers, drill, CPL/BOM, STEP).
`run.sh` refills the copper pours and saves the board file again; the result should be unchanged,
so check `git diff` afterwards. It also points `KICAD9_3DMODEL_DIR` at `lib/3d`; opened in a normal
KiCad, the board uses your installed 3D model library instead.

```sh
mkdir -p build
docker create --name cs-kicad --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD":/work -w /work kicad/kicad:9.0 bash /work/run.sh
tools/fab_only.sh
```

Full regenerate and re-route: `tools/build.sh` (also needs a `cs-route` container from
`eclipse-temurin:25-jre` running `route.sh`, and `lib/tools/freerouting-2.5.0.jar` from the
Freerouting GitHub releases). Check DRC every time.

The schematic: `python3 tools/draw_schematic.py` writes `docs/schematic.svg`, and fails if any pin
differs from the generator's netlist or from the routed board.

## Licences

Copyright (c) 2026 MulletBoy. See [LICENSE.md](LICENSE.md).

- **Hardware** (board, Gerbers, schematic, cable diagram, renders): [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt)
- **Firmware and tools:** [MIT](LICENSES/MIT.txt)
- **Third-party:**
  - `lib/coolant-sense.pretty` and `lib/3d`: stock footprints and 3D models from the
    [KiCad libraries](https://www.kicad.org/libraries/license/), CC BY-SA 4.0 with the KiCad
    libraries exception (see [lib/LICENSE.md](lib/LICENSE.md));
  - `lib/tmpl`: KiCad 9 default board settings and project template;
  - the firmware build fetches TinyUSB (MIT), ST's cmsis-device-f0 (Apache-2.0) and Arm CMSIS 5
    core headers (Apache-2.0) into `firmware/ext/`; none of it is stored here.
- The T1 circuit (10k pull-up to 5 V, 10k B 3950 NTC) was taken from Singularity Computers'
  published FanGuardian firmware. No code from it is used.
