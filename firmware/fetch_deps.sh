#!/bin/bash
# Fetch the third-party sources the firmware builds against (kept out of git).
#   TinyUSB 0.21.0 (MIT), ST cmsis-device-f0 v2.3.8 (Apache-2.0), Arm CMSIS_5 5.9.0 core headers (Apache-2.0)
set -e
cd "$(dirname "$0")"
mkdir -p ext
cd ext
if [ ! -d tinyusb ]; then
  git clone -q --depth 1 --branch 0.21.0 https://github.com/hathach/tinyusb.git tinyusb
fi
if [ ! -d cmsis-device-f0 ]; then
  git clone -q --depth 1 --branch v2.3.8 https://github.com/STMicroelectronics/cmsis-device-f0.git cmsis-device-f0
fi
if [ ! -d cmsis-core ]; then
  mkdir -p cmsis-core
  for f in core_cm0.h cmsis_compiler.h cmsis_gcc.h cmsis_version.h; do
    curl -sfL -o "cmsis-core/$f" "https://raw.githubusercontent.com/ARM-software/CMSIS_5/5.9.0/CMSIS/Core/Include/$f"
  done
fi
echo "deps ok: $(ls)"
