# Licences

Copyright (c) 2026 MulletBoy

| Part of the project | Licence | Text |
|---|---|---|
| Hardware: `coolant-sense.kicad_pcb`, `.kicad_pro`, `fab/`, `renders/`, `docs/` (schematic, cable diagram) | CERN Open Hardware Licence v2, Permissive (CERN-OHL-P-2.0) | [LICENSES/CERN-OHL-P-2.0.txt](LICENSES/CERN-OHL-P-2.0.txt) |
| Firmware (`firmware/`) and tools (`tools/`, `run.sh`, `route.sh`) | MIT | [LICENSES/MIT.txt](LICENSES/MIT.txt) |
| KiCad library footprints and 3D models (`lib/`) | CC BY-SA 4.0 with the KiCad libraries exception | [lib/LICENSE.md](lib/LICENSE.md) |

The firmware build downloads TinyUSB (MIT), ST cmsis-device-f0 (Apache-2.0) and Arm CMSIS 5 core
headers (Apache-2.0) into `firmware/ext/`; they are not part of this repository.
