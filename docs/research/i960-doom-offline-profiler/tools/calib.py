#!/usr/bin/env pypy3
"""Run the card's cache_bench kernels in the interpreter and fit a cycle-cost model
to the times measured on the AcceleRAID 160 (artifacts/current/cache-baseline-20261018)."""
import sys, struct, subprocess, json
sys.path.insert(0, sys.argv[1]); from i960fast import CPU
elf, nm, out = sys.argv[2], sys.argv[3], sys.argv[4]
d = open(elf, 'rb').read()
phoff, = struct.unpack_from('<I', d, 28); phentsize, phnum = struct.unpack_from('<HH', d, 42)
sym = {l.split()[2]: int(l.split()[0], 16) for l in subprocess.check_output([nm, elf], universal_newlines=True).splitlines() if len(l.split()) == 3}
rows = []
for kind in range(7):
    for lines in (256, 128):
        c = CPU(4 << 20, 0x100000, 0x1000)
        for i in range(phnum):
            t, off, va, pa, fsz, msz = struct.unpack_from('<6I', d, phoff + i * phentsize)
            if t == 1 and fsz: c.mem[va:va + fsz] = d[off:off + fsz]
        c.cache = True; c.dc_lines = lines; c.r[16] = kind; c.r[1] = 0x300000; c.r[31] = 0x300000 - 64
        c.run(sym['_entry'], 10**9)
        rows.append(dict(kind=kind, dcache_bytes=lines * 16, insns=c.steps, loads=c.loads, stores=c.stores, read_miss_words=c.dmiss_rd, read_miss_lines=c.dmiss_line, store_miss=c.dmiss_wr, result=c.r[16]))
        print(rows[-1])
json.dump(rows, open(out, 'w'), indent=1)
