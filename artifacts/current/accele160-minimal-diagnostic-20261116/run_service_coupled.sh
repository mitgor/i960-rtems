#!/bin/sh
# Bounded offline Debian/QEMU/i960 replay, no card access.
set -eu
image=$1
out=$2
mkdir -p "$out"
python3 rtems/accele160/emulator/qemu/test_native_card.py \
  --emulator rtems/accele160/emulator/build/accele160-emu \
  --image "$image" \
  --qemu /Users/mit/Library/Caches/i960/qemu-6.2.0/build/qemu-system-x86_64 \
  --bios artifacts/current/accele160-bcv-gate-20261025/bios.bin \
  --kernel artifacts/current/accele160-myrs-guest-20261116/vmlinuz-6.1.0-55-amd64 \
  --initrd artifacts/current/accele160-myrs-guest-20261116/initramfs-myrs.cpio.gz \
  --memory-mb 512 --seconds 65 \
  --health-dma1 --pdev-dma1 --mirror-followups --next-observe --next-mirror \
  --rom-output "$out/rom.json" --serial-output "$out/serial.log" \
  --emulator-output "$out/emu.log" --qemu-stderr-output "$out/qemu.log" \
  > "$out/run.txt" 2>&1
