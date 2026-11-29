#!/usr/bin/env pypy3
"""Run one function of a statically linked i960 ELF in the interpreter and print its result.
usage: run_entry.py ELF NM [SYMBOL] [--peek SYM,...] [--max-steps N]   (prints JSON)"""
import sys, struct, subprocess, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from i960fast import CPU, Trap
args = [a for a in sys.argv[1:] if not a.startswith('--')]; elf, nm = args[0], args[1]; entry = args[2] if len(args) > 2 else '_entry'
opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
d = open(elf, 'rb').read(); phoff, = struct.unpack_from('<I', d, 28); phentsize, phnum = struct.unpack_from('<HH', d, 42)
sym = {l.split()[2]: int(l.split()[0], 16) for l in subprocess.check_output([nm, elf], universal_newlines=True).splitlines() if len(l.split()) == 3}
c = CPU(4 << 20, 0x100000, 0x40000)
for i in range(phnum):
    t, off, va, pa, fsz, msz = struct.unpack_from('<6I', d, phoff + i * phentsize)
    if t == 1 and fsz: c.mem[va:va + fsz] = d[off:off + fsz]
c.cache = True; c.r[1] = 0x300000; c.r[31] = 0x300000 - 64; status = 'returned'
try: c.run(sym[entry], int(opt('--max-steps', 2 * 10**9)))
except Trap as e: status = 'trap: %s' % e
print(json.dumps(dict(status=status, result=c.r[16], instructions=c.steps, loads=c.loads, stores=c.stores, byte_or_short_stores=c.stores_sub,
                      peek={n: c.rd32(sym[n]) for n in filter(None, opt('--peek', '').split(','))})))
