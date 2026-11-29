#!/usr/bin/env python3
"""Find instructions in a raw i960 image that address the on-chip data RAM (0x000-0x3ff)
with absolute addressing (MEMA absolute, or MEMB absolute displacement).
usage: intram_scan.py IMAGE BASE_HEX [--list]
Raw scans also hit data words that look like instructions, so treat single hits with care."""
import sys, struct, collections
d = open(sys.argv[1], 'rb').read(); base = int(sys.argv[2], 16)
LOAD = {0x80: 'ldob', 0x88: 'ldos', 0x90: 'ld', 0x98: 'ldl', 0xa0: 'ldt', 0xb0: 'ldq', 0xc0: 'ldib', 0xc8: 'ldis'}
STORE = {0x82: 'stob', 0x8a: 'stos', 0x92: 'st', 0x9a: 'stl', 0xa2: 'stt', 0xb2: 'stq', 0xc2: 'stib', 0xca: 'stis'}
hits = collections.defaultdict(lambda: [0, 0]); rows = []
i = 0
while i + 4 <= len(d):
    w, = struct.unpack_from('<I', d, i); op = w >> 24; n = 4; addr = None
    if op in LOAD or op in STORE:
        if not w & 0x3000: addr = w & 0xfff                      # MEMA absolute offset
        elif (w & 0x3000) == 0x3000 and ((w >> 10) & 0xf) == 0xc and i + 8 <= len(d) and not w & 0x3ff & ~0x380:
            addr, = struct.unpack_from('<I', d, i + 4); n = 8    # MEMB absolute displacement
        if addr is not None and addr < 0x400:
            hits[addr & ~3][1 if op in STORE else 0] += 1
            rows.append((base + i, (LOAD.get(op) or STORE.get(op)), addr))
    i += n if addr is not None and n == 8 else 4
print('%s: %d instructions address 0x000-0x3ff' % (sys.argv[1].split('/')[-1], len(rows)))
print('word   loads stores')
for a in sorted(hits): print('0x%03x %5d %5d' % (a, hits[a][0], hits[a][1]))
if '--list' in sys.argv:
    for r in rows: print('%08x %-5s 0x%03x' % r)
