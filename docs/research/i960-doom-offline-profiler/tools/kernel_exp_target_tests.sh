#!/bin/bash
# Offline target-code tests for the opt-in kernel experiments (rtems/accele160/doom_dma/
# EXPERIMENTS.md). Real i960 objects run in the interpreter; nothing touches a card.
# usage: kernel_exp_target_tests.sh REPO TOOLCHAIN_PREFIX [DOOM_PLATFORM_O WAD]
#   TOOLCHAIN_PREFIX  e.g. /opt/i960/tools (uses bin/i960-coff-gcc and bin/i960-elf-{ld,nm})
#   DOOM_PLATFORM_O   optional doom-platform.o; with WAD, runs 64 frames of the real
#                     engine through the stack trampoline and compares frame hashes
set -euo pipefail
repo=$(cd "$1" && pwd); tc=$(cd "$2" && pwd); here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
cc="$tc/bin/i960-coff-gcc -mrp -Os -fno-builtin -ffreestanding"; ld=$tc/bin/i960-elf-ld; nm=$tc/bin/i960-elf-nm
acc=$repo/rtems/accele160; fail=0
echo "== libc.c on the i960: baseline and word-memory experiment"
for variant in base word; do
 def=""; [[ $variant == word ]] && def=-DACCELE_EXP_WORD_MEM
 $cc $def -c "$acc/libc.c" -o "$work/libc-$variant.o"
 $cc -c "$acc/test_libc.c" -o "$work/test_libc.o"
 $ld -Ttext=0x100000 -e _entry "$work/test_libc.o" "$work/libc-$variant.o" -o "$work/libc-$variant.elf"
 out=$(pypy3 "$here/run_entry.py" "$work/libc-$variant.elf" "$nm" _entry --peek _libc_cases,_libc_failures)
 echo "$variant: $out"
 python3 -c "import json,sys; j=json.loads(sys.argv[1]); sys.exit(not (j['status']=='returned' and j['result']==0 and j['peek']['_libc_cases']==11212 and j['peek']['_libc_failures']==0))" "$out" || fail=1
done
echo "== stack trampoline with synthetic callees (needs a doom-platform.o only as link base)"
if [[ $# -ge 4 ]]; then
 image=$3; wad=$4
 $cc -c "$acc/doom_dma/test_exp_stack_shim.c" -o "$work/shim.o"
 $tc/bin/i960-coff-gcc -mrp -c "$acc/doom_dma/exp_stack.S" -o "$work/exp_stack.o"
 $ld -r "$work/shim.o" "$work/exp_stack.o" -o "$work/shimall.o"
 $ld -Ttext=0x100000 -e _doom_engine_entry -o "$work/probe.elf" "$image" "$work/shimall.o"
 depth=0x$($nm "$work/probe.elf" | awk '$3=="_shim_depth"{print $1}')
 run(){ pypy3 "$here/doomrun.py" --image "$image" --extra-obj "$work/shimall.o" --ld "$ld" --nm "$nm" --wad "$wad" --out "$work/r.json" "$@" >/dev/null 2>&1 || true; }
 for d in 0 10 300; do
  run --entry _exp_test_synthetic --poke $depth=$d --peek _shim_fatal,_shim_done,_shim_swaps,_exp_stack_peak --frames 1 --warm 1 --max-steps 30000000
  python3 - "$work/r.json" $d <<'P' || fail=1
import json,sys
j=json.load(open(sys.argv[1])); p=j['peek']; ok=j['status'].startswith('returned') and p['_shim_fatal']==0 and p['_shim_done']==1 and p['_shim_swaps']==4
print('depth %s: %s peak %d bytes %s' % (sys.argv[2], j['status'], p['_exp_stack_peak'], 'ok' if ok else 'FAIL')); sys.exit(not ok)
P
 done
 for d in 600 5000; do
  run --entry _exp_test_synthetic --poke $depth=$d --peek _shim_fatal,_shim_done --frames 1 --warm 1 --max-steps 30000000
  python3 - "$work/r.json" $d <<'P' || fail=1
import json,sys
j=json.load(open(sys.argv[1])); p=j['peek']; ok=p['_shim_fatal']==0x77e12 and p['_shim_done']==0
print('depth %s (overflow): fatal %#x %s' % (sys.argv[2], p['_shim_fatal'], 'ok' if ok else 'FAIL')); sys.exit(not ok)
P
 done
 echo "== real engine, 64 frames, direct entry against trampoline entry"
 run --frames 64 --warm 8; cp "$work/r.json" "$work/direct.json"
 run --entry _exp_test_entry --peek _shim_fatal,_shim_bounds_ok,_shim_block --frames 64 --warm 8 --dump-range 0x1000000:65536:"$work/stack.bin"
 python3 - "$work/direct.json" "$work/r.json" "$work/stack.bin" <<'P' || fail=1
import json,sys,struct
a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2])); w=struct.unpack('<16384I',open(sys.argv[3],'rb').read())
same=[x['hash'] for x in a['per_frame']]==[x['hash'] for x in b['per_frame']] and len(a['per_frame'])==64
guards=all(x==0x5aa55aa5 for x in w[:256]) and all(x==0x5aa55aa5 for x in w[-256:])
ok=same and guards and b['peek']['_shim_fatal']==0 and b['peek']['_shim_bounds_ok']==1 and b['peek']['_shim_block']==0x1000000
print('frames identical: %s, guards intact: %s, deepest frame %d bytes into the stack %s' % (same, guards, b['max_frame_pointer']+64-0x1000400, 'ok' if ok else 'FAIL')); sys.exit(not ok)
P
else
 echo "skipped (no doom-platform.o and WAD given)"
fi
[[ $fail == 0 ]] && echo "ALL TARGET TESTS PASSED" || { echo "FAILURES"; exit 1; }
