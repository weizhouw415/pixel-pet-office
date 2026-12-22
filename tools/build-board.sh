#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
boards="${BOARDS_DIR:-$(cd .. && pwd)}"
keys="${STATION_KEYS:-$boards/pixel-pet-station/firmware/PetStation}"
work="${OFFICE_BUILD:-$HOME/Library/Application Support/PixelOffice/build}"
mkdir -p "$work/PetStation" "$work/cache"
rsync -a --exclude=ble_identity.h --exclude=voice_key.h firmware/PetStation/ "$work/PetStation/"
install -m 600 "$keys/voice_key.h" "$keys/ble_identity.h" "$work/PetStation/"
export ARDUINO_BUILD_CACHE_PATH="$work/cache"
# Leave room for a full 12-message inbox underneath the voice confirmation window.
arduino-cli compile --jobs 6 --fqbn esp32:esp32:esp32s3:PSRAM=opi,FlashSize=16M,CDCOnBoot=cdc,PartitionScheme=default_8MB \
  --library "$boards/board_apps/vendor/arduino-libraries/lvgl" \
  --build-property 'compiler.cpp.extra_flags=-DLV_CONF_SKIP -DLV_MEM_SIZE=81920' --build-property 'compiler.c.extra_flags=-DLV_CONF_SKIP -DLV_MEM_SIZE=81920' \
  --build-path "$work/output" "$work/PetStation"
