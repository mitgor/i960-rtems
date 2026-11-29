# Reproducing RC1

Use the patched3 i960 GCC 3.3.6 toolchain, its i960 ELF binutils, Newlib 1.11.0 and RTEMS libraries built with the same compiler and ACCELE_EXP_WORD_MEM. The [toolchain reproduction notes](../../../../docs/research/i960-doom-offline-profiler/MAC-REPRODUCTION-20261129.md) cover the Linux build environment. Archive 37d75fcc into a fresh study directory to preserve the exact context of the research patch. Run these commands from the repository root with STUDY set to that empty directory.

```sh
git archive 37d75fcc game rtems loader host card_profiles docs/research artifacts/doom-m1-20261011/doomgeneric-source.tar.gz | tar -x -C "$STUDY"
(cd "$STUDY" && git apply docs/research/i960-doom-offline-profiler/tools/all-prototypes.patch)
mkdir "$STUDY/native"
git archive HEAD game rtems loader host card_profiles | tar -x -C "$STUDY/native"
python3 - "$STUDY/native/game/doom/runtime/platform/build.py" <<'PY'
import sys
from pathlib import Path
path = Path(sys.argv[1])
source = path.read_text()
assert source.count("flags=['-Os',") == 1
path.write_text(source.replace("flags=['-Os',", "flags=['-O2',"))
PY
```

For the native export, use this release's commit in place of HEAD when rebuilding a later checkout. Mount the study directory at /study, the reproduction workspace at /work and this recipe directory at /recipe in the Linux amd64 toolchain container. Start with a fresh /work/var/v43-RC1 output path. Set RTEMS_BUILD to the path inside the container containing the matching context.o, libc.o and librtems-bounded.a.

```sh
TREE=/study bash /recipe/engine.sh v43-RC1
bash /recipe/package.sh
cc -O2 -shared -fPIC /study/native/host/accele160/doom_native/frame_fnv.c -o /study/frame_fnv.so
```

The two play engines use the same optimized engine object. Their platform objects select different WAD startup protocols. The native image includes the relocated engine in its RAM1 runner. The RTEMS kernel links the identity header generated from its own admitted engine.
