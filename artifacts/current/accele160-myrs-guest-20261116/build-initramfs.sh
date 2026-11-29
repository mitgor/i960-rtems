#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 2 ]]; then
  echo "usage: $0 KERNEL_EXTRACT_DIR OUTPUT_DIR" >&2
  exit 2
fi
kernel=$1
out=$2
mkdir -p "$out/root/bin" "$out/root/lib/modules" "$out/root/proc" "$out/root/sys" "$out/root/dev"
cp "$out/init" "$out/root/init"
cp "$out/busybox" "$out/root/bin/busybox"
for module in scsi_common scsi_mod raid_class myrs; do
  path=$(find "$kernel/lib/modules" -name "$module.ko" -print -quit)
  test -n "$path"
  cp "$path" "$out/root/lib/modules/$module.ko"
done
chmod +x "$out/root/init" "$out/root/bin/busybox"
(cd "$out/root" && find . -print0 | cpio --null -o --format=newc 2>/dev/null | gzip -9) > "$out/initramfs-myrs.cpio.gz"
