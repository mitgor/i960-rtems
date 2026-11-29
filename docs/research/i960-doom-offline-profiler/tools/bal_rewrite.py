#!/usr/bin/env python3
"""Post-link rewrite of calls to leaf procedures in a relocatable i960 ELF object.

usage: bal_rewrite.py IN.o OUT.o

For every `callx _f` whose target has a leaf entry `f.lf` in the same section, write
`bal f.lf` (PC-relative, no relocation needed) followed by `mov g0,g0`, and remove
the relocation entry of the old displacement word.

REQUIRES code built with gcc-3.3.6-i960-leafproc-return.patch. Without that fix most leaf
procedures return to the caller's caller when entered with `bal`.
Prototype: handles one executable section, REL relocations, little-endian ELF32."""
import struct, sys
src, dst = sys.argv[1], sys.argv[2]
d = bytearray(open(src, 'rb').read())
assert d[:4] == b'\x7fELF' and d[4] == 1 and d[5] == 1
shoff, = struct.unpack_from('<I', d, 32); shentsize, shnum, shstrndx = struct.unpack_from('<HHH', d, 46)
sh = [list(struct.unpack_from('<10I', d, shoff + i * shentsize)) for i in range(shnum)]   # name type flags addr off size link info align entsize
def cstr(tab, o): e = d.index(0, tab + o); return d[tab + o:e].decode()
names = [cstr(sh[shstrndx][4], s[0]) for s in sh]
total = 0
for ri, r in enumerate(sh):
    if r[1] != 9: continue                                    # SHT_REL
    tsec = r[7]; symtab = sh[r[6]]; strtab = sh[symtab[6]][4]; tbase = sh[tsec][4]
    if not sh[tsec][2] & 4: continue                          # executable sections only
    nsym = symtab[5] // 16
    syms = [struct.unpack_from('<IIIBBH', d, symtab[4] + 16 * i) for i in range(nsym)]   # name value size info other shndx
    sname = [cstr(strtab, s[0]) for s in syms]
    call_entry = {sname[i]: syms[i][1] for i in range(nsym) if syms[i][5] == tsec and sname[i].startswith('_')}
    lf_of = {}                                                # call-entry offset -> bal-entry offset
    for i in range(nsym):
        if syms[i][5] == tsec and sname[i].endswith('.lf') and ('_' + sname[i][:-3]) in call_entry:
            lf_of[call_entry['_' + sname[i][:-3]]] = syms[i][1]
    dropped = set()
    for k in range(r[5] // 8):
        ro = r[4] + 8 * k; off, info = struct.unpack_from('<II', d, ro)
        if info & 0xff != 2 or off < 4: continue              # R_960_32 only
        s = syms[info >> 8]
        if s[5] != tsec: continue
        target = s[1] + struct.unpack_from('<I', d, tbase + off)[0]
        if target not in lf_of or struct.unpack_from('<I', d, tbase + off - 4)[0] != 0x86003000: continue
        ip = off - 4
        struct.pack_into('<II', d, tbase + ip, 0x0b000000 | ((lf_of[target] - ip) & 0xfffffc), 0x5c801610)
        dropped.add(k)
        total += 1
    if dropped:
        # Remove the relocation entries of the rewritten displacement words: compact the table
        # and shrink the section size, so tools that only accept R_960_32 keep working.
        keep = b''.join(bytes(d[r[4] + 8 * k:r[4] + 8 * k + 8]) for k in range(r[5] // 8) if k not in dropped)
        d[r[4]:r[4] + len(keep)] = keep
        d[r[4] + len(keep):r[4] + r[5]] = bytes(r[5] - len(keep))
        struct.pack_into('<I', d, shoff + ri * shentsize + 20, len(keep))
open(dst, 'wb').write(d)
print('rewrote %d call sites' % total)
