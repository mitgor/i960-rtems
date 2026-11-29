#!/bin/sh
# Usage: sim/run.sh [AW]   (default 14; 20 runs the 1 MiB CRC scan with a backdoor-loaded SRAM)
set -e
cd "$(dirname "$0")"
AW=${1:-14}
CRC=$(python3 - "$AW" <<'PY'
import sys, zlib, random
n = 1 << int(sys.argv[1]); random.seed(160)
img = bytes(random.randrange(256) for _ in range(n))
open("img.hex", "w").write("\n".join("%02x" % b for b in img) + "\n")
print("%08x" % zlib.crc32(img))
PY
)
DEF=""; [ "$AW" -ge 20 ] && DEF="-DBIG"
iverilog -g2005 -Wall $DEF -P tb.AW=$AW -o tb.vvp ../rtl/flash_bridge.v tb_flash_bridge.v
vvp -n tb.vvp +crc=$CRC
