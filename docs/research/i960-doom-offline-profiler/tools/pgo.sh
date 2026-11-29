#!/bin/bash
# Two-pass profile-guided build using GCC 3.3.6 arc profiles collected in the interpreter.
# usage: pgo.sh NAME TOOLCHAIN [platform-extra-args...]   (flag overrides via environment, as for variant.sh)
set -e
S=$(cd "$(dirname "$0")/../.." && pwd); N=$1; TC=$2; shift 2
T=$S/opt/tree; W=$S/opt/var/$N; rm -rf $W; mkdir -p $W; X=$S/tc/$TC/bin/i960-coff-
WAD=$S/opt/wad/x/usr/share/games/doom/freedoom1.wad
for PASS in gen use; do
  DOOM_PGO=$PASS python3 $T/game/doom/build.py --work $W/eng --archive $T/artifacts/doom-m1-20261011/doomgeneric-source.tar.gz --target i960 --card-profile accele160 --cross $X --newlib $S/repro/nl/newlib-1.11.0 --arena-runtime --wad-cache --wad-profile --platform-runtime --startup --checkpoints --point-side-o0 --visible --play --fast-render --fast-columns --wide-screen-copy > $W/eng-$PASS.log 2>&1
  rm -rf $W/plat
  python3 $T/game/doom/runtime/platform/build.py --newlib $S/repro/nl/newlib-1.11.0 --out $W/plat --doom $W/eng/doomgeneric-e257a09527062bfb986b6e5e0780839b6cbd5b71/doomgeneric --engine $W/eng/i960/doom-engine.o --target i960 --cross $X --startup --checkpoints --visible --play --persistent-play --double-buffer --frame-profile --cpu-profile --wad-profile --no-fnv --direct-frame --low-detail "$@" > $W/plat-$PASS.log 2>&1
  if [ $PASS = gen ]; then
    pypy3 $S/opt/sim/doomrun.py --image $W/plat/doom-platform.o --ld $S/tc/stock/bin/i960-elf-ld --nm $S/tc/stock/bin/i960-elf-nm --wad $WAD --out $S/opt/var/$N-gen.json --frames 168 --warm 8 --keys "$(cat $S/opt/sim/keys.txt)" --dump-da > $W/run-gen.log 2>&1; grep "wrote" $W/run-gen.log
  else
    pypy3 $S/opt/sim/doomrun.py --image $W/plat/doom-platform.o --ld $S/tc/stock/bin/i960-elf-ld --nm $S/tc/stock/bin/i960-elf-nm --wad $WAD --out $S/opt/var/$N.json --frames 168 --warm 8 --cache --keys "$(cat $S/opt/sim/keys.txt)" > $W/run.log 2>&1; head -2 $W/run.log
  fi
done
