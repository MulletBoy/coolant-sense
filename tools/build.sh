#!/bin/bash
# Full board build: generate -> export DSN -> autoroute -> import -> pours -> DRC/renders/fab.
set -e
cd "$(dirname "$0")/.."
python3 -I tools/gen_board.py --no-zones
echo dsn > build/mode;  docker start -a ${KICAD_CONTAINER:-cs-kicad} | tail -1
python3 -I tools/dsn_inset.py build/route.dsn
docker start -a ${ROUTE_CONTAINER:-cs-route} | grep -E 'Auto-routing stage completed|could not be routed|Net |->' || true
echo ses > build/mode;  docker start -a ${KICAD_CONTAINER:-cs-kicad} | tail -1
python3 -I tools/fix_necks.py
python3 -I tools/gen_board.py --add-zones
echo full > build/mode; docker start -a ${KICAD_CONTAINER:-cs-kicad} | tail -1
python3 -I tools/make_fab.py
grep Found fab/drc-report.txt
