#!/bin/bash
# Patched GCC 3.3.6 (CC clobbers in i960.md) into $T/patched; reuses the stock binutils.
set -e
T=$(cd "$(dirname "$0")" && pwd); S=$(dirname "$T"); P=$T/patched
cd $T
rm -rf gcc-3.3.6-patched && cp -a gcc-3.3.6 gcc-3.3.6-patched
(cd gcc-3.3.6-patched && patch -p1 < $S/patch/gcc-3.3.6-i960-cc-clobber.patch)
mkdir -p $P/bin
for t in ar ranlib as ld nm objcopy objdump strip; do ln -sf $T/stock/bin/i960-elf-$t $P/bin/i960-elf-$t; ln -sf $T/stock/bin/i960-elf-$t $P/bin/i960-coff-$t; done
export PATH=$P/bin:$PATH
rm -rf b-gcc-patched && mkdir b-gcc-patched && cd b-gcc-patched
CC="gcc -std=gnu89 -fcommon -w -U_FORTIFY_SOURCE -O1" ../gcc-3.3.6-patched/configure --target=i960-coff --prefix=$P --with-as=$P/bin/i960-elf-as --with-ld=$P/bin/i960-elf-ld --enable-languages=c --disable-nls --without-headers --with-newlib --disable-shared --disable-threads --enable-obsolete > configure.log 2>&1
make -j4 MAKEINFO=true all-gcc > make.log 2>&1 && make MAKEINFO=true install-gcc > install.log 2>&1
echo PATCHED-DONE
