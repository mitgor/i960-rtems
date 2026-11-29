#!/usr/bin/env bash
set -euo pipefail
name=$1
toolchain=$2
shift 2
root=/work
tree=${TREE:-/work/tree}
mkdir -p /home/mit/i960/tools/bin
ln -sfn "$root/tc/stock/bin/i960-elf-size" /home/mit/i960/tools/bin/i960-elf-size
var="$root/var/$name"
mkdir -p "$var"
export PATH="$root/tc/$toolchain/bin:$root/tc/stock/bin:$PATH"
prefix="$root/tc/$toolchain/bin/i960-coff-"
python3 "$tree/game/doom/build.py" --work "$var/eng" \
  --archive "$tree/artifacts/doom-m1-20261011/doomgeneric-source.tar.gz" \
  --target i960 --card-profile accele160 --cross "$prefix" \
  --newlib "$root/src/newlib-1.11.0" \
  --arena-runtime --wad-cache --wad-profile --platform-runtime --startup \
  --checkpoints --point-side-o0 --visible --play --fast-render --fast-columns \
  --wide-screen-copy > "$var/eng.log" 2>&1
doom_dir=$(find "$var/eng" -maxdepth 1 -type d -name 'doomgeneric-*' -print -quit)
detail_args=(--low-detail)
if [[ ${DETAIL:-low} == high ]]; then detail_args=(); fi
python3 "$tree/game/doom/runtime/platform/build.py" \
  --newlib "$root/src/newlib-1.11.0" --out "$var/plat" \
  --doom "$doom_dir/doomgeneric" --engine "$var/eng/i960/doom-engine.o" \
  --target i960 --cross "$prefix" --startup --checkpoints --visible --play \
  --persistent-play --double-buffer --frame-profile --cpu-profile --wad-profile \
  --no-fnv --direct-frame "${detail_args[@]}" "$@" > "$var/plat.log" 2>&1
echo "built $name"
