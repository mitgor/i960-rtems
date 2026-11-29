#!/bin/sh
# Native check of libc.c, baseline and word-memory experiment, under sanitizers.
set -eu
src=$(cd "$(dirname "$0")" && pwd); out=${1:-/tmp/accele-libc-test}; mkdir -p "$out"
for variant in "" "-DACCELE_EXP_WORD_MEM"; do
 cc -m32 -O1 -g -Wall -Wextra -fno-builtin -ffreestanding -fsanitize=address,undefined -fno-sanitize-recover=all \
   $variant "$src/libc.c" "$src/test_libc.c" -o "$out/test_libc"
 printf '%s: ' "${variant:-baseline}"; "$out/test_libc"
 cc -m32 -O2 -fno-builtin -ffreestanding $variant "$src/libc.c" "$src/test_libc.c" -o "$out/test_libc_o2"
 printf '%s -O2: ' "${variant:-baseline}"; "$out/test_libc_o2"
done
