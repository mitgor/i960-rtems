#!/bin/sh
# Native tests for the opt-in kernel experiments. Needs a 32-bit capable host compiler.
set -eu
src=$(cd "$(dirname "$0")" && pwd); out=${1:-/tmp/doom-experiments-test}; mkdir -p "$out"
cc -m32 -O1 -g -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=all \
  "$src/test_experiments.c" -o "$out/test_experiments"
"$out/test_experiments"
cc -m32 -O2 -Wall -Wextra "$src/test_experiments.c" -o "$out/test_experiments_o2" && "$out/test_experiments_o2"
