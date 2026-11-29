#!/bin/bash
# Build the engine images for proposed card sessions 1 and 2 with the project's own
# AcceleRAID builder (game/doom/play/accele160/build.py), offline. Nothing touches a card.
#
# usage: prepare_card_sessions.sh REPO OUT PATCHED_PREFIX NEWLIB [RTEMS_BUILD]
#   REPO            a checkout of this repository (read only; a clean export is made)
#   OUT             new output directory
#   PATCHED_PREFIX  prefix of the patched toolchain (from toolchain-patched.sh.diff)
#   NEWLIB          the newlib-1.11.0 tree the builders expect
#   RTEMS_BUILD     the accepted AcceleRAID RTEMS build directory. Without it the kernel
#                   stage fails, as it did offline; engine, platform, pack and admission
#                   outputs are complete before that stage.
# Session 1: unchanged sources, patched compiler.
# Session 2: all-prototypes.patch applied, calibration recorder on, nothing else enabled.
# The builder compiles the kernel with the same --cross. To keep the kernel on the accepted
# compiler, rerun rtems/accele160/doom_dma/build.sh by hand with the accepted toolchain's
# bin directory after copying OUT/sN/admission/engine_identity.h into its source directory.
set -e
REPO=$(cd "$1" && pwd); OUT=$2; PFX=$(cd "$3" && pwd); NEWLIB=$(cd "$4" && pwd); RT=${5:-$OUT/no-rtems}
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT" "$RT"; OUT=$(cd "$OUT" && pwd)
for t in clean proto; do mkdir "$OUT/$t"; (cd "$REPO" && git archive HEAD game rtems host loader card_profiles artifacts/doom-m1-20261011/doomgeneric-source.tar.gz) | tar x -C "$OUT/$t"; done
(cd "$OUT/proto" && patch -sp1 < "$HERE/all-prototypes.patch")
ARGS="--archive $OUT/clean/artifacts/doom-m1-20261011/doomgeneric-source.tar.gz --newlib $NEWLIB --rtems-build $RT --cross $PFX/bin/i960-coff-"
python3 "$OUT/clean/game/doom/play/accele160/build.py" --work "$OUT/s1" $ARGS || echo "session 1: builder stopped (see $OUT/s1/*.log)"
PLAT_DEFS="-DDOOM_CALIB2 -DC2_READ_ECC_CONTROL" python3 "$OUT/proto/game/doom/play/accele160/build.py" --work "$OUT/s2" $ARGS || echo "session 2: builder stopped (see $OUT/s2/*.log)"
for s in s1 s2; do python3 - "$OUT/$s" <<'P'
import json, sys, hashlib, pathlib
w = pathlib.Path(sys.argv[1]); m = json.loads((w / 'admission/manifest.json').read_text())
print(w.name, 'image', hashlib.sha256((w / 'platform-cross/doom-platform.o').read_bytes()).hexdigest()[:16], 'memory', m['memory_bytes'], 'admission', m['admission_bytes'], 'linker_match', m['linker_match'], 'kernel', 'built' if (w / 'kernel/app.o').exists() else 'not built')
P
done
