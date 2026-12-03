#!/bin/bash
# Entry point for the Freerouting container (image eclipse-temurin:25-jre, project mounted at /work).
# Needs lib/tools/freerouting-2.5.0.jar (download from the Freerouting GitHub releases).
cd /work
java -jar lib/tools/freerouting-2.5.0.jar -de build/route.dsn -do build/route.ses -mp 200 -mt 8 \
  --gui.enabled=false --router.automatic_neckdown=false --router.copper_to_edge_clearance_um=300 2>&1 \
  | grep -vE 'DEBUG|TRACE' | grep -iE 'neck|edge|setting|Auto-routing stage|could not|Net |->|optimi|unknown|invalid' | tail -30
