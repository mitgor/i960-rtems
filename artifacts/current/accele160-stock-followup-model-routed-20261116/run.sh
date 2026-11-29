#!/bin/sh
set -eu
python3 rtems/accele160/emulator/qemu/test_preboot_card.py \
  --emulator rtems/accele160/emulator/build/accele160-emu \
  --image artifacts/current/accele160-second-spare-20261026/rawflash-0/data.bin \
  --qemu /Users/mit/Library/Caches/i960/qemu-6.2.0/build/qemu-system-x86_64 \
  --bios artifacts/current/accele160-bcv-gate-20261025/bios.bin \
  --kernel artifacts/current/accele160-myrs-guest-20261116/vmlinuz-6.1.0-55-amd64 \
  --initrd artifacts/current/accele160-myrs-guest-20261116/initramfs-myrs.cpio.gz \
  --kernel-append 'console=ttyS0 earlyprintk=serial nokaslr' \
  --memory-mb 512 --seconds 65 \
  --auto-isp-no-device-queue --route-isp-pirsr-bit0 \
  --require-natural-priority \
  --explore-live-firmware --trace-live-reply \
  --explore-set-mbox-bridge --explore-mmbox-doorbell-observe \
  --explore-stock-ring-memory --explore-stock-ring-mirror \
  --explore-stock-followup-observe \
  --rom-output artifacts/current/accele160-stock-followup-model-routed-20261116/rom.json \
  --serial-output artifacts/current/accele160-stock-followup-model-routed-20261116/serial.log \
  --emulator-output artifacts/current/accele160-stock-followup-model-routed-20261116/emu.log \
  --qemu-stderr-output artifacts/current/accele160-stock-followup-model-routed-20261116/qemu.log \
  > artifacts/current/accele160-stock-followup-model-routed-20261116/run.txt 2>&1
