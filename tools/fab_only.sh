#!/bin/bash
# Rebuild fill/DRC/renders/fab outputs from the committed (routed) board, without re-routing.
# Use this unless the placement or hand routes changed. tools/build.sh re-routes with
# Freerouting, whose results vary from run to run.
set -e
cd "$(dirname "$0")/.."
echo full > build/mode; docker start -a ${KICAD_CONTAINER:-cs-kicad} | tail -1
python3 -I tools/make_fab.py
grep Found fab/drc-report.txt
