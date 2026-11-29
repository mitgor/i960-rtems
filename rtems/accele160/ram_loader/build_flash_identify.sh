#!/usr/bin/env bash
# Offline cross-build. This script never opens a PCI device or writes flash.
set -euo pipefail
if [[ $# != 2 ]]; then
  echo "usage: $0 TOOLCHAIN_BIN OUT_DIR" >&2
  exit 2
fi
tools_bin=$(cd "$1" && pwd)
src=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$2"
out=$(cd "$2" && pwd)
"$tools_bin/i960-coff-gcc" -mrp -Os -fno-builtin -ffreestanding \
  -c "$src/flash_identify_payload.c" -o "$out/flash_identify.o"
"$tools_bin/i960-coff-gcc" -mrp -c "$src/flash_identify_entry.S" \
  -o "$out/flash_identify_entry.o"
"$tools_bin/i960-elf-ld" -T "$src/payload.ld" \
  -Map "$out/flash_identify.map" -o "$out/flash_identify.elf" \
  "$out/flash_identify_entry.o" "$out/flash_identify.o"
"$tools_bin/i960-elf-objcopy" -O binary \
  "$out/flash_identify.elf" "$out/flash_identify.bin"
"$tools_bin/i960-elf-nm" -n "$out/flash_identify.elf" \
  > "$out/flash_identify.symbols"
python3 - "$out" "$src" <<'PY'
from pathlib import Path
import sys

out, src = map(Path, sys.argv[1:])
image = (out / "flash_identify.bin").read_bytes()
if not 0 < len(image) <= 4096:
    raise ValueError("flash identify payload must fit in one RAM1 page")
entries = [line.split() for line in
           (out / "flash_identify.symbols").read_text().splitlines()
           if line.split() and line.split()[-1].endswith("ram_payload_entry")]
if len(entries) != 1 or int(entries[0][0], 16) != 0xc0710000:
    raise ValueError("RAM1 entry symbol is not at the load base")
image = image.ljust(4096, b"\x00")
(out / "flash_identify-page.bin").write_bytes(image)
sys.path.insert(0, str(src))
from manifest import describe
import json
(out / "flash_identify-manifest.json").write_text(
    json.dumps(describe(image, 0), indent=2) + "\n")
PY
