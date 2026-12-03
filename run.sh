#!/bin/bash
# Entry point for the KiCad 9 tool container (image kicad/kicad:9.0, project mounted at /work). Mode comes from build/mode:
#   dsn  - export build/route.dsn for Freerouting
#   ses  - import build/route.ses into the board
#   full - fill zones, DRC, renders, fab exports (default)
set -e
cd /work
export KICAD9_3DMODEL_DIR=/work/lib/3d
MODE=$(cat /work/build/mode 2>/dev/null || echo full)
case "$MODE" in
dsn)
  python3 -c "import pcbnew; b=pcbnew.LoadBoard('/work/coolant-sense.kicad_pcb'); print('dsn', pcbnew.ExportSpecctraDSN(b, '/work/build/route.dsn'))" ;;
ses)
  python3 -c "import pcbnew; b=pcbnew.LoadBoard('/work/coolant-sense.kicad_pcb'); print('ses', pcbnew.ImportSpecctraSES(b, '/work/build/route.ses')); pcbnew.SaveBoard('/work/coolant-sense.kicad_pcb', b)" ;;
full)
  python3 - <<'PY'
import pcbnew
b = pcbnew.LoadBoard('/work/coolant-sense.kicad_pcb')
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard('/work/coolant-sense.kicad_pcb', b)
PY
  kicad-cli pcb drc --severity-all --format json -o /work/build-drc.json /work/coolant-sense.kicad_pcb >/dev/null 2>&1 || true
  kicad-cli pcb drc --severity-all --format report -o /work/fab/drc-report.txt /work/coolant-sense.kicad_pcb >/dev/null 2>&1 || true
  mkdir -p /work/renders /work/fab/gerbers
  for s in top bottom; do
    kicad-cli pcb render -o /work/renders/$s.png --side $s -w 1800 -h 700 --quality high /work/coolant-sense.kicad_pcb >/dev/null 2>&1
  done
  kicad-cli pcb render -o /work/renders/iso.png --rotate '-50,0,35' -w 1600 -h 1000 --zoom 0.8 --quality high --perspective /work/coolant-sense.kicad_pcb >/dev/null 2>&1
  kicad-cli pcb render -o /work/renders/side.png --side front -w 1800 -h 500 --zoom 1.6 --quality high /work/coolant-sense.kicad_pcb >/dev/null 2>&1
  kicad-cli pcb export gerbers -o /work/fab/gerbers/ -l F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts --subtract-soldermask /work/coolant-sense.kicad_pcb >/dev/null
  kicad-cli pcb export drill -o /work/fab/gerbers/ --format excellon --excellon-units mm --generate-map --map-format gerberx2 /work/coolant-sense.kicad_pcb >/dev/null
  kicad-cli pcb export pos -o /work/fab/pos.csv --format csv --units mm --side both /work/coolant-sense.kicad_pcb >/dev/null
  kicad-cli pcb export step -o /work/fab/coolant-sense.step --subst-models /work/coolant-sense.kicad_pcb >/dev/null 2>&1 || echo "step export failed (non-fatal)"
  echo full done ;;
esac
