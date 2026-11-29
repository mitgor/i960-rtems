#!/bin/bash
# Patched GCC 3.3.6 (CC clobbers in i960.md) into $T/patched; reuses the stock binutils.
set -e
T=$(cd "$(dirname "$0")" && pwd); S=$(dirname "$T"); P=$T/patched2
cd $T
rm -rf gcc-3.3.6-patched2 && cp -a gcc-3.3.6 gcc-3.3.6-patched2
(cd gcc-3.3.6-patched2 && patch -p1 < $S/patch/gcc-3.3.6-i960-cc-clobber.patch && patch -p1 < $S/patch/gcc-3.3.6-i960-host64-literal.patch)
mkdir -p $P/bin
for t in ar ranlib as ld nm objcopy objdump strip; do ln -sf $T/stock/bin/i960-elf-$t $P/bin/i960-elf-$t; ln -sf $T/stock/bin/i960-elf-$t $P/bin/i960-coff-$t; done
export PATH=$P/bin:$PATH
rm -rf b-gcc-patched2 && mkdir b-gcc-patched2 && cd b-gcc-patched2
CC="gcc -std=gnu89 -fcommon -w -U_FORTIFY_SOURCE -O1" ../gcc-3.3.6-patched2/configure --target=i960-coff --prefix=$P --with-as=$P/bin/i960-elf-as --with-ld=$P/bin/i960-elf-ld --enable-languages=c --disable-nls --without-headers --with-newlib --disable-shared --disable-threads --enable-obsolete > configure.log 2>&1
make -j4 MAKEINFO=true all-gcc > make.log 2>&1 && make MAKEINFO=true install-gcc > install.log 2>&1
echo PATCHED2-DONE
