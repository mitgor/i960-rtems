#!/usr/bin/env bash
# Cross-builds a RAM-only APP1 probe. It never opens a PCI device.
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
  -c "$src/probe.c" -o "$out/probe.o"
"$tools_bin/i960-coff-gcc" -mrp -c "$src/entry.S" -o "$out/entry.o"
"$tools_bin/i960-elf-ld" -T "$src/link.ld" \
  -Map "$out/probe.map" -o "$out/probe.elf" \
  "$out/entry.o" "$out/probe.o"
"$tools_bin/i960-elf-objcopy" -O binary "$out/probe.elf" "$out/probe.bin"
"$tools_bin/i960-elf-nm" -n "$out/probe.elf" > "$out/probe.symbols"
python3 - "$out" "$src" <<'PY'
from pathlib import Path
import json
import sys

out, src = map(Path, sys.argv[1:])
image = (out / "probe.bin").read_bytes()
if not 0 < len(image) <= 4096:
    raise ValueError("APP1 probe must fit one RAM1 page")
entries = [line.split() for line in (out / "probe.symbols").read_text().splitlines()
           if line.split() and line.split()[-1] == "_ram_payload_entry"]
if len(entries) != 1 or int(entries[0][0], 16) != 0xC0710000:
    raise ValueError("APP1 entry must be at RAM1 load base")
image = image.ljust(4096, b"\x00")
(out / "probe-page.bin").write_bytes(image)
sys.path.insert(0, str(src.parent / "ram_loader"))
from manifest import describe
(out / "probe-manifest.json").write_text(json.dumps(describe(image, 0), indent=2) + "\n")
PY
