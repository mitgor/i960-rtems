#!/bin/bash
# Build one engine/platform variant from the scratch tree and profile it in the interpreter.
# usage: variant.sh NAME TOOLCHAIN(stock|patched|patched2) [platform-extra-args...]   (flag overrides via environment)
set -e
S=$(cd "$(dirname "$0")/../.." && pwd); N=$1; TC=$2; shift 2
T=$S/opt/tree; W=$S/opt/var/$N; rm -rf $W; mkdir -p $W
X=$S/tc/$TC/bin/i960-coff-
python3 $T/game/doom/build.py --work $W/eng --archive $T/artifacts/doom-m1-20261011/doomgeneric-source.tar.gz --target i960 --card-profile accele160 --cross $X --newlib $S/repro/nl/newlib-1.11.0 --arena-runtime --wad-cache --wad-profile --platform-runtime --startup --checkpoints --point-side-o0 --visible --play --fast-render --fast-columns --wide-screen-copy $ENGINE_EXTRA > $W/eng.log 2>&1
python3 $T/game/doom/runtime/platform/build.py --newlib $S/repro/nl/newlib-1.11.0 --out $W/plat --doom $W/eng/doomgeneric-e257a09527062bfb986b6e5e0780839b6cbd5b71/doomgeneric --engine $W/eng/i960/doom-engine.o --target i960 --cross $X --startup --checkpoints --visible --play --persistent-play --double-buffer --frame-profile --cpu-profile --wad-profile --no-fnv --direct-frame ${LOWDETAIL---low-detail} "$@" > $W/plat.log 2>&1
pypy3 $S/opt/sim/doomrun.py --image $W/plat/doom-platform.o --ld $S/tc/stock/bin/i960-elf-ld --nm $S/tc/stock/bin/i960-elf-nm --wad $S/opt/wad/x/usr/share/games/doom/freedoom1.wad --out $S/opt/var/$N.json --frames 168 --warm 8 --cache --keys "$(cat $S/opt/sim/keys.txt)" > $W/run.log 2>&1
head -3 $W/run.log
