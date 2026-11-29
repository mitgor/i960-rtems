#!/bin/sh
# Offline i960 emulator only. IMAGE and OUTPUT must be explicit.
set -eu
image=$1
output=$2
shift 2
python3 rtems/accele160/emulator/test_native_set_mem_mbox_gate.py \
  --emulator rtems/accele160/emulator/build/accele160-emu \
  --image "$image" \
  --sixth-request artifacts/current/accele160-native-ring-followup-observer-20261116/matching-set-mbox-request.bin \
  --ring-slot artifacts/current/accele160-stock-mmbox-fixture-20261116/first-command-slot.bin \
  --ring-reply \
  --followup-slot1 artifacts/current/accele160-stock-mmbox-fixture-20261116/followup-slot1.bin \
  --followup-slot2 artifacts/current/accele160-stock-mmbox-fixture-20261116/followup-slot2.bin \
  --health-reply --pdev-reply \
  --next-slot3 artifacts/current/accele160-native-next-boundary-20261116/slot3-64.bin \
  --next-slot4 artifacts/current/accele160-native-next-boundary-20261116/slot4-64.bin \
  --repeat-info-reply --output "$output" "$@"
