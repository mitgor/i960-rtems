#!/bin/bash
# Builds binutils 2.27 (i960-elf) + stock gcc 3.3.6 (i960-coff) into $T/stock, same recipe as repo toolchain.sh
set -e
T=$(cd "$(dirname "$0")" && pwd); S=$(dirname "$T"); P=$T/stock
cd $T
[ -d binutils-2.27 ] || tar xzf $S/bu/binutils_2.27.orig.tar.gz
[ -d gcc-3.3.6 ] || tar xjf $S/g33/gcc-3.3-3.3.6.orig/gcc-3.3.6.tar.bz2
rm -rf b-bu && mkdir b-bu && cd b-bu
../binutils-2.27/configure --target=i960-elf --prefix=$P --enable-obsolete --disable-werror --disable-nls --disable-gdb > configure.log 2>&1
make -j4 MAKEINFO=true > make.log 2>&1 && make MAKEINFO=true install > install.log 2>&1
cd ..
for t in ar ranlib as ld nm objcopy objdump strip; do ln -sf i960-elf-$t $P/bin/i960-coff-$t; done
export PATH=$P/bin:$PATH
rm -rf b-gcc && mkdir b-gcc && cd b-gcc
CC="gcc -std=gnu89 -fcommon -w -U_FORTIFY_SOURCE -O1" ../gcc-3.3.6/configure --target=i960-coff --prefix=$P --with-as=$P/bin/i960-elf-as --with-ld=$P/bin/i960-elf-ld --enable-languages=c --disable-nls --without-headers --with-newlib --disable-shared --disable-threads --enable-obsolete > configure.log 2>&1
make -j4 MAKEINFO=true all-gcc > make.log 2>&1 && make MAKEINFO=true install-gcc > install.log 2>&1
echo STOCK-DONE
