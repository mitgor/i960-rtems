#!/bin/bash
# Compile the pinned DoomGeneric sources with stock and patched GCC 3.3.6 (same flags as game/doom/build.py i960 base)
# usage: build_doom_both.sh REPO OPT   (OPT e.g. -Os or -O2)
R=$1; OPT=${2:--Os}
H=$(cd "$(dirname "$0")" && pwd); T=$(dirname "$H")/tc
SRC=$H/src/doomgeneric-e257a09527062bfb986b6e5e0780839b6cbd5b71/doomgeneric
for v in stock patched; do
  O=$H/work/doom$OPT-$v; rm -rf $O; mkdir -p $O; : > $O/failed.txt
  for f in $(grep '^SRC_DOOM' $SRC/Makefile | sed 's/^SRC_DOOM = //'); do
    b=${f%.o}; [ $b = doomgeneric_xlib ] && continue
    $T/$v/bin/i960-coff-gcc -std=gnu99 $OPT -fno-strict-aliasing -fcommon -DCMAP256 -DDOOMGENERIC_RESX=320 -DDOOMGENERIC_RESY=200 -I$SRC \
      -mrp -ffreestanding -fno-builtin -I$R/game/doom/include -I$H/nl/newlib-1.11.0/newlib/libc/include -mold-align -c $SRC/$b.c -o $O/$b.o 2>>$O/errors.log || echo $b >> $O/failed.txt
  done
  echo "$v $OPT: $(ls $O/*.o | wc -l) objects, $(wc -l < $O/failed.txt) failed"
done
