set -eu
cd /study
x=/work/tc/patched3/bin/i960-coff-
v=/work/var/v43-RC1
export PATH=/work/tc/patched3/bin:$PATH
eng=$(find "$v/eng" -maxdepth 1 -name 'doomgeneric-*' -type d)
python3 native/game/doom/runtime/platform/build.py --newlib /work/src/newlib-1.11.0 --out /study/platform-doom2 --doom "$eng/doomgeneric" --engine "$v/eng/i960/doom-engine.o" --target i960 --cross "$x" --startup --checkpoints --visible --play --persistent-play --double-buffer --frame-profile --cpu-profile --wad-profile --no-fnv --direct-frame --low-detail --fast-memory --doom2
for t in native rtems; do
  src=platform-doom2
  tree=native
  if [ "$t" = rtems ]; then src=$v/plat; tree=.; fi
  mkdir -p "$t-bal"
  cp "$src/build.json" "$t-bal/"
  python3 docs/research/i960-doom-offline-profiler/tools/bal_rewrite.py "$src/doom-platform.o" "$t-bal/doom-platform.o"
  python3 "$tree/game/doom/runtime/platform/pack_engine.py" --build "$t-bal" --out "$t-pack" --cross "$x"
  python3 "$tree/game/doom/runtime/engine/admit.py" "$t-pack" --build "$t-bal" --out "$t-admit" --cross "$x" --play --pingpong
done
python3 native/host/accele160/doom_native/pack_engine_ram.py --template native-admit/template.bin --relocations native-admit/relocations.bin --engine-manifest native-admit/manifest.json --out relocated --destination 0xc0810000
sed 's/0x10000/0x0/' native-pack/10000.ld > native-pack/zero.ld
i960-elf-ld -T native-pack/zero.ld native-bal/doom-platform.o -o native-pack/zero.elf
python3 native/rtems/accele160/doom_ram/build_runner.py --engine relocated/engine-relocated.bin --engine-record relocated/engine-relocated.json --engine-elf native-pack/zero.elf --toolchain-bin /work/tc/patched3/bin --out runner --continuous --cache-upper --engine-cached
cp rtems-admit/engine_identity.h rtems/accele160/doom_dma/
DOOM_REUSABLE=1 DOOM_KEY_FIFO_SUPPORT=1 DOOM_PERSISTENT=1 DOOM_FPS_FRAMES=32 DOOM_EXP_ARENA_STACK=1 DOOM_EXP_KERNEL_CACHE=1 DOOM_EXP_BIU_PREFETCH=1 ACCELE_EXP_HAZARD_SCAN=1 bash rtems/accele160/doom_dma/build.sh "${RTEMS_BUILD:?set RTEMS_BUILD to the patched3 RTEMS library build}" /work/tc/patched3/bin /study/kernel
