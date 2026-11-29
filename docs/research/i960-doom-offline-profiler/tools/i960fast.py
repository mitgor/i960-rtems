#!/usr/bin/env pypy3
"""i960 user-mode interpreter tuned for PyPy, with per-address execution counters and
optional cache models. Instruction semantics are those of i960mini.py (which passed 629 of
694 gcc.c-torture tests); this file restructures memory access for speed and adds profiling.

Not modelled: supervisor state, faults, interrupts, timing. Register frames are kept in a
host list instead of on the guest stack, so longjmp across frames is not supported.
"""
M32 = 0xffffffff

class Trap(Exception):
    pass

class Stop(Exception):
    pass

class CPU:
    def __init__(self, mem_size, text_base, text_size):
        self.mem = bytearray(mem_size)
        self.msize = mem_size
        self.r = [0] * 36
        self.cc = 0
        self.ip = 0
        self.trace_controls = 0
        self.frames = []
        self.hooks = {}
        self.hook_base = mem_size          # addresses >= hook_base are host hooks
        self.steps = 0
        self.tb = text_base
        self.cnt = [0] * (text_size // 4 + 2)
        self.dmiss = [0] * (text_size // 4 + 2)
        self.cache = False                 # enable cache models
        self.dc_lines = 256                # 4 KB direct mapped, 16-byte lines
        self.dtag = [-1] * 4096
        self.dval = [0] * 4096
        self.word_valid = True             # a miss validates only the accessed word
        self.multi_valid = False           # ldl/ldt/ldq validate every word they read (within one line)
        self.store_valid = False           # a store to a matching line validates its word
        self.dmiss_line = 0
        self.dline = [0] * (mem_size >> 4)   # read misses per 16-byte data line
        self.pinned = bytearray(mem_size >> 4) # lines modelled as on-chip data RAM (never miss)
        self.pin_loads = 0
        self.pin_stores = 0
        self.watch = {}
        self.ic_sets = 512                 # 16 KB two-way, 16-byte lines
        self.itag0 = [-1] * 4096
        self.itag1 = [-1] * 4096
        self.ilru = [0] * 4096
        self.imiss = 0
        self.dmiss_rd = 0
        self.dmiss_wr = 0
        self.loads = 0
        self.stores_far = 0
        self.stores_sub = 0
        self.maxfp = 0                     # highest frame pointer reached (the i960 stack grows upward)
        self.store_alloc = False           # Jx write-allocate: a word or multi-word store that misses takes the line
        self.sdram = False; self.sd_tab = None; self.sd_open = {}   # sd_tab: leaf id per 1 KiB page (1 KiB pages: 32-bit data bus)
        self.pg_rd = 0; self.pg_wr = 0; self.pg_if = 0; self.bus_rd = 0; self.bus_wr = 0; self.bus_if = 0
        self.last_store_line = 0
        self.taken = 0
        self.nottaken = 0
        self.stores = 0
        self.calls = 0
        self.rets = 0
        self.depth = 0
        self.maxdepth = 0
        self.rc_n = 8                      # register cache frames
        self.rc_cached = 0
        self.rc_spill = 0
        self.rc_fill = 0
        self.mmio_write = None             # callable(addr, value) for word stores outside RAM
        self.mmio = None                   # callable(addr) for reads outside RAM

    def rd32(self, a):
        m = self.mem
        return m[a] | (m[a + 1] << 8) | (m[a + 2] << 16) | (m[a + 3] << 24)

    def wr32(self, a, v):
        m = self.mem
        m[a] = v & 255; m[a + 1] = (v >> 8) & 255; m[a + 2] = (v >> 16) & 255; m[a + 3] = (v >> 24) & 255

    def cstr(self, a):
        m = self.mem; e = a
        while m[e]:
            e += 1
        return bytes(m[a:e])

    def run(self, entry, max_steps):
        mem = self.mem; msize = self.msize; r = self.r; cnt = self.cnt; tb = self.tb
        frames = self.frames; hook_base = self.hook_base; hooks = self.hooks
        cc = self.cc; ip = entry; steps = self.steps; limit = steps + max_steps
        cache = self.cache; dtag = self.dtag; dmask = self.dc_lines - 1; dmiss = self.dmiss
        itag0 = self.itag0; itag1 = self.itag1; ilru = self.ilru; imask = self.ic_sets - 1; lastiline = -1
        rc_n = self.rc_n; dval = self.dval; word_valid = self.word_valid; store_valid = self.store_valid; multi_valid = self.multi_valid; store_alloc = self.store_alloc; sdram = self.sdram; sd_tab = self.sd_tab; sd_open = self.sd_open; watch = self.watch; dline = self.dline; pinned = self.pinned
        try:
            while True:
                if ip >= hook_base:
                    self.cc = cc; self.ip = ip; self.steps = steps
                    hooks[ip](self)
                    cc = self.cc; cache = self.cache
                    # return from hook: emulate ret
                    if not frames:
                        return
                    r[31] = r[0]
                    r[0:16] = frames.pop()
                    ip = r[2]
                    self.rets += 1; self.depth -= 1
                    if self.rc_cached == 0: self.rc_fill += 1
                    else: self.rc_cached -= 1
                    continue
                steps += 1
                if steps > limit:
                    raise Trap('step limit')
                w = mem[ip] | (mem[ip + 1] << 8) | (mem[ip + 2] << 16) | (mem[ip + 3] << 24)
                ci = (ip - tb) >> 2
                cnt[ci] += 1
                if cache:
                    il = ip >> 4
                    if il != lastiline:
                        lastiline = il; s = il & imask
                        if itag0[s] == il: ilru[s] = 1
                        elif itag1[s] == il: ilru[s] = 0
                        else:
                            self.imiss += 1
                            if sdram:
                                self.bus_if += 1; pg = ip >> 10; lf = sd_tab[pg]
                                if sd_open.get(lf) != pg: sd_open[lf] = pg; self.pg_if += 1
                            if ilru[s]: itag1[s] = il; ilru[s] = 0
                            else: itag0[s] = il; ilru[s] = 1
                op = w >> 24
                nxt = ip + 4
                if op >= 0x80:                                    # MEM
                    reg = (w >> 19) & 31
                    if not w & 0x1000:
                        addr = w & 0xfff
                        if w & 0x2000:
                            addr = (addr + r[(w >> 14) & 31]) & M32
                    else:
                        mode = (w >> 10) & 0xf
                        if mode == 4:
                            addr = r[(w >> 14) & 31]
                        elif mode == 7:
                            addr = (r[(w >> 14) & 31] + (r[w & 31] << ((w >> 7) & 7))) & M32
                        else:
                            disp = mem[nxt] | (mem[nxt + 1] << 8) | (mem[nxt + 2] << 16) | (mem[nxt + 3] << 24)
                            nxt += 4
                            if mode == 5: addr = (disp + nxt) & M32
                            elif mode == 0xc: addr = disp
                            elif mode == 0xd: addr = (disp + r[(w >> 14) & 31]) & M32
                            elif mode == 0xe: addr = (disp + (r[w & 31] << ((w >> 7) & 7))) & M32
                            elif mode == 0xf: addr = (disp + r[(w >> 14) & 31] + (r[w & 31] << ((w >> 7) & 7))) & M32
                            else: raise Trap('bad MEMB mode %x at %08x' % (mode, ip))
                    if op == 0x8c:                                # lda
                        r[reg] = addr
                    elif op == 0x84:                              # bx
                        ip = addr
                        if addr in watch:
                            self.steps = steps; watch[addr](self)
                        continue
                    elif op == 0x85:                              # balx
                        r[reg] = nxt; ip = addr; continue
                    elif op == 0x86:                              # callx
                        r[2] = nxt
                        frames.append(r[0:16])
                        fp = (r[1] + 63) & ~63
                        r[0] = r[31]
                        for k in range(3, 16): r[k] = 0
                        r[31] = fp; r[1] = fp + 64
                        if fp > self.maxfp: self.maxfp = fp
                        ip = addr
                        self.calls += 1; self.depth += 1
                        if self.depth > self.maxdepth: self.maxdepth = self.depth
                        if self.rc_cached == rc_n: self.rc_spill += 1
                        else: self.rc_cached += 1
                        if addr in watch:
                            self.steps = steps; watch[addr](self)
                        continue
                    else:
                        if addr + 16 > msize:
                            if op & 2 and self.mmio_write is not None:
                                self.steps = steps; self.mmio_write(addr, r[reg] & M32)
                                ip = nxt; continue
                            if op & 2 or self.mmio is None:
                                raise Trap('access outside memory %08x at %08x' % (addr, ip))
                            r[reg] = self.mmio(addr) & M32
                            ip = nxt; continue
                        if cache:
                            dl = addr >> 4; s = dl & dmask; wb = 1 << ((addr >> 2) & 3)
                            if op & 2:
                                if op != 0x92 and op < 0x98: self.stores_sub += 1   # byte or 16-bit store
                                dd = dl - self.last_store_line
                                if dd > 1 or dd < -1: self.stores_far += 1
                                self.last_store_line = dl
                            if pinned[dl]:
                                if op & 2: self.stores += 1; self.pin_stores += 1
                                else: self.loads += 1; self.pin_loads += 1
                            elif op & 2:
                                self.stores += 1
                                if sdram:
                                    self.bus_wr += 1; pg = addr >> 10; lf = sd_tab[pg]
                                    if sd_open.get(lf) != pg: sd_open[lf] = pg; self.pg_wr += 1
                                if store_alloc and (op == 0x92 or op >= 0x98):
                                    if op != 0x92: wb = (3 if op == 0x9a else (7 if op == 0xa2 else 15)) << ((addr >> 2) & 3) & 15
                                    if dtag[s] != dl: self.dmiss_wr += 1; dtag[s] = dl; dval[s] = wb
                                    else: dval[s] |= wb
                                elif dtag[s] != dl: self.dmiss_wr += 1
                                elif store_valid: dval[s] |= wb
                            else:
                                self.loads += 1
                                if multi_valid and op >= 0x98: wb = (3 if op == 0x98 else (7 if op == 0xa0 else 15)) << ((addr >> 2) & 3) & 15
                                if dtag[s] != dl:
                                    self.dmiss_line += 1; self.dmiss_rd += 1; dtag[s] = dl; dval[s] = wb if word_valid else 15; dmiss[ci] += 1; dline[dl] += 1
                                    if sdram:
                                        self.bus_rd += 1; pg = addr >> 10; lf = sd_tab[pg]
                                        if sd_open.get(lf) != pg: sd_open[lf] = pg; self.pg_rd += 1
                                elif dval[s] & wb != wb:
                                    self.dmiss_rd += 1; dval[s] |= wb; dmiss[ci] += 1; dline[dl] += 1
                                    if sdram:
                                        self.bus_rd += 1; pg = addr >> 10; lf = sd_tab[pg]
                                        if sd_open.get(lf) != pg: sd_open[lf] = pg; self.pg_rd += 1
                        if op == 0x90:
                            r[reg] = mem[addr] | (mem[addr + 1] << 8) | (mem[addr + 2] << 16) | (mem[addr + 3] << 24)
                        elif op == 0x92:
                            v = r[reg]
                            mem[addr] = v & 255; mem[addr + 1] = (v >> 8) & 255; mem[addr + 2] = (v >> 16) & 255; mem[addr + 3] = (v >> 24) & 255
                        elif op == 0x80:
                            r[reg] = mem[addr]
                        elif op == 0x82 or op == 0xc2:
                            mem[addr] = r[reg] & 255
                        elif op == 0x88:
                            r[reg] = mem[addr] | (mem[addr + 1] << 8)
                        elif op == 0x8a or op == 0xca:
                            v = r[reg]
                            mem[addr] = v & 255; mem[addr + 1] = (v >> 8) & 255
                        elif op == 0xc0:
                            v = mem[addr]
                            r[reg] = (v | 0xffffff00) if v & 0x80 else v
                        elif op == 0xc8:
                            v = mem[addr] | (mem[addr + 1] << 8)
                            r[reg] = (v | 0xffff0000) if v & 0x8000 else v
                        elif op == 0x98 or op == 0xa0 or op == 0xb0:
                            n = 2 if op == 0x98 else (3 if op == 0xa0 else 4)
                            for k in range(n):
                                a = addr + 4 * k
                                r[reg + k] = mem[a] | (mem[a + 1] << 8) | (mem[a + 2] << 16) | (mem[a + 3] << 24)
                        elif op == 0x9a or op == 0xa2 or op == 0xb2:
                            n = 2 if op == 0x9a else (3 if op == 0xa2 else 4)
                            for k in range(n):
                                a = addr + 4 * k; v = r[reg + k]
                                mem[a] = v & 255; mem[a + 1] = (v >> 8) & 255; mem[a + 2] = (v >> 16) & 255; mem[a + 3] = (v >> 24) & 255
                        else:
                            raise Trap('MEM op %02x at %08x' % (op, ip))
                    ip = nxt
                    continue
                if op >= 0x40:                                    # REG
                    o = (op << 4) | ((w >> 7) & 0xf)
                    d = (w >> 19) & 31
                    f2 = (w >> 14) & 31
                    f1 = w & 31
                    s1 = f1 if w & 0x800 else r[f1]
                    s2 = f2 if w & 0x1000 else r[f2]
                    ip = nxt
                    if o == 0x590 or o == 0x591: r[d] = (s2 + s1) & M32
                    elif o == 0x592 or o == 0x593: r[d] = (s2 - s1) & M32
                    elif o == 0x5cc: r[d] = s1
                    elif o == 0x598: r[d] = (s2 >> s1) if s1 < 32 else 0
                    elif o == 0x59c or o == 0x59e: r[d] = ((s2 << s1) & M32) if s1 < 32 else 0
                    elif o == 0x59b:
                        k = s1 if s1 < 31 else 31
                        r[d] = ((s2 | ~M32) >> k) & M32 if s2 & 0x80000000 else s2 >> k
                    elif o == 0x581: r[d] = s2 & s1
                    elif o == 0x587: r[d] = s2 | s1
                    elif o == 0x586: r[d] = s2 ^ s1
                    elif o == 0x5a0:
                        cc = 4 if s1 < s2 else (2 if s1 == s2 else 1)
                    elif o == 0x5a1:
                        a = s1 - 0x100000000 if s1 & 0x80000000 else s1
                        b = s2 - 0x100000000 if s2 & 0x80000000 else s2
                        cc = 4 if a < b else (2 if a == b else 1)
                    elif o == 0x701 or o == 0x741:
                        a = s2 - 0x100000000 if s2 & 0x80000000 else s2
                        b = s1 - 0x100000000 if s1 & 0x80000000 else s1
                        r[d] = (a * b) & M32
                    elif o == 0x670:
                        p = s1 * s2
                        r[d] = p & M32; r[d + 1] = (p >> 32) & M32
                    elif o == 0x5dc:
                        r[d] = s1; r[d + 1] = 0 if w & 0x800 else r[f1 + 1]
                    elif o == 0x5ec or o == 0x5fc:
                        n = 3 if o == 0x5ec else 4
                        vals = ([s1] + [0] * (n - 1)) if w & 0x800 else [r[f1 + k] for k in range(n)]
                        for k in range(n): r[d + k] = vals[k]
                    elif o == 0x59d:
                        k = s1 & 31
                        r[d] = (((s2 << k) | (s2 >> (32 - k))) & M32) if k else s2
                    elif o == 0x59a:
                        a = s2 - 0x100000000 if s2 & 0x80000000 else s2
                        k = s1 if s1 < 31 else 31
                        r[d] = (-((-a) >> k) if a < 0 else a >> k) & M32
                    elif o == 0x5b0:
                        t = s2 + s1 + ((cc >> 1) & 1)
                        ov = ((~(s2 ^ s1) & (s2 ^ t)) >> 31) & 1
                        cc = (((t >> 32) & 1) << 1) | ov
                        r[d] = t & M32
                    elif o == 0x5b2:
                        t = s2 + ((~s1) & M32) + ((cc >> 1) & 1)
                        ov = (((s2 ^ s1) & (s2 ^ t)) >> 31) & 1
                        cc = (((t >> 32) & 1) << 1) | ov
                        r[d] = t & M32
                    elif o == 0x5a4 or o == 0x5a6:
                        cc = 4 if s1 < s2 else (2 if s1 == s2 else 1)
                        r[d] = (s2 + (1 if o == 0x5a4 else -1)) & M32
                    elif o == 0x5a5 or o == 0x5a7:
                        a = s1 - 0x100000000 if s1 & 0x80000000 else s1
                        b = s2 - 0x100000000 if s2 & 0x80000000 else s2
                        cc = 4 if a < b else (2 if a == b else 1)
                        r[d] = (s2 + (1 if o == 0x5a5 else -1)) & M32
                    elif o == 0x5a2 or o == 0x5a3:
                        if not cc & 4:
                            if o == 0x5a2: a = s1; b = s2
                            else:
                                a = s1 - 0x100000000 if s1 & 0x80000000 else s1
                                b = s2 - 0x100000000 if s2 & 0x80000000 else s2
                            cc = 2 if a <= b else 1
                    elif o == 0x58f:
                        r[d] = (s2 | (1 << (s1 & 31))) if cc & 2 else (s2 & ~(1 << (s1 & 31)) & M32)
                    elif o == 0x641 or o == 0x640:
                        v = s1 if o == 0x641 else (~s1 & M32)
                        if v: r[d] = v.bit_length() - 1; cc = 2
                        else: r[d] = M32; cc = 0
                    elif o == 0x671:
                        n = ((r[f2 + 1] << 32) | r[f2]) if not w & 0x1000 else f2
                        if s1 == 0: raise Trap('ediv by zero at %08x' % (ip - 4))
                        r[d] = (n % s1) & M32; r[d + 1] = (n // s1) & M32
                    elif o == 0x708:
                        if s1 == 0: raise Trap('remo by zero at %08x' % (ip - 4))
                        r[d] = s2 % s1
                    elif o == 0x70b:
                        if s1 == 0: raise Trap('divo by zero at %08x' % (ip - 4))
                        r[d] = s2 // s1
                    elif o == 0x748 or o == 0x74b or o == 0x749:
                        a = s2 - 0x100000000 if s2 & 0x80000000 else s2
                        b = s1 - 0x100000000 if s1 & 0x80000000 else s1
                        if b == 0: raise Trap('divide by zero at %08x' % (ip - 4))
                        q = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
                        if o == 0x74b: r[d] = q & M32
                        elif o == 0x748: r[d] = (a - q * b) & M32
                        else: r[d] = (a % b) & M32
                    elif o == 0x66d or o == 0x66c or o == 0x66f:
                        pass                                      # flushreg / fmark / syncf (synchronous memory model)
                    elif o == 0x654 and s1 == 0:                 # modtc with zero mask only reads TC
                        r[d] = self.trace_controls
                    elif o == 0x65c:                              # dcctl: report a 4 KB direct-mapped cache, enabled
                        r[d] = 0x8221
                    elif o == 0x65b or o == 0x658 or o == 0x659 or o == 0x65a:   # icctl / intctl / sysctl / intdis-class: no effect modelled
                        pass
                    elif 0x780 <= o <= 0x7ff:
                        mask = (o >> 4) & 7; lo = o & 0xf
                        take = (mask & cc) if mask else cc == 0
                        if lo == 4: r[d] = s2 if take else s1
                        elif lo < 2:
                            if take: r[d] = (s2 + s1) & M32
                        elif lo < 4:
                            if take: r[d] = (s2 - s1) & M32
                        else: raise Trap('REG op %03x at %08x' % (o, ip - 4))
                    elif o == 0x582: r[d] = s2 & ~s1 & M32
                    elif o == 0x584: r[d] = ~s2 & s1 & M32
                    elif o == 0x588: r[d] = ~(s2 | s1) & M32
                    elif o == 0x589: r[d] = ~(s2 ^ s1) & M32
                    elif o == 0x58a: r[d] = ~s1 & M32
                    elif o == 0x58b: r[d] = (s2 | ~s1) & M32
                    elif o == 0x58d: r[d] = (~s2 | s1) & M32
                    elif o == 0x58e: r[d] = ~(s2 & s1) & M32
                    elif o == 0x580: r[d] = s2 ^ (1 << (s1 & 31))
                    elif o == 0x583: r[d] = s2 | (1 << (s1 & 31))
                    elif o == 0x58c: r[d] = s2 & ~(1 << (s1 & 31)) & M32
                    elif o == 0x5ae: cc = 2 if (s2 >> (s1 & 31)) & 1 else 0
                    elif o == 0x5ac:                              # scanbyte
                        x = s1 ^ s2
                        cc = 2 if (not x & 0xff) or (not x & 0xff00) or (not x & 0xff0000) or (not x & 0xff000000) else 0
                    elif o == 0x5ad:                              # bswap
                        r[d] = ((s1 & 0xff) << 24) | ((s1 & 0xff00) << 8) | ((s1 >> 8) & 0xff00) | (s1 >> 24)
                    elif o == 0x650:                              # modify
                        r[d] = ((s2 & s1) | (r[d] & ~s1)) & M32
                    elif o == 0x651:                              # extract
                        r[d] = (r[d] >> (s1 & 31)) & ((1 << s2) - 1 if s2 < 32 else M32)
                    elif o == 0x5cd or o == 0x5ce or o == 0x5cf:
                        raise Trap('unimplemented move %03x at %08x' % (o, ip - 4))
                    else:
                        raise Trap('REG op %03x at %08x' % (o, ip - 4))
                    continue
                if op < 0x20:                                     # CTRL
                    disp = w & 0xfffffc
                    if disp & 0x800000: disp -= 0x1000000
                    if op == 0x08: ip = (ip + disp) & M32; self.taken += 1
                    elif op == 0x09:
                        r[2] = nxt
                        frames.append(r[0:16])
                        fp = (r[1] + 63) & ~63
                        r[0] = r[31]
                        for k in range(3, 16): r[k] = 0
                        r[31] = fp; r[1] = fp + 64
                        if fp > self.maxfp: self.maxfp = fp
                        ip = (ip + disp) & M32
                        self.calls += 1; self.depth += 1
                        if self.depth > self.maxdepth: self.maxdepth = self.depth
                        if self.rc_cached == rc_n: self.rc_spill += 1
                        else: self.rc_cached += 1
                    elif op == 0x0a:
                        if not frames:
                            return
                        r[31] = r[0]
                        r[0:16] = frames.pop()
                        ip = r[2]
                        self.rets += 1; self.depth -= 1
                        if self.rc_cached == 0: self.rc_fill += 1
                        else: self.rc_cached -= 1
                    elif op == 0x0b:
                        r[30] = nxt; ip = (ip + disp) & M32
                    elif op >= 0x10 and op <= 0x17:
                        mask = op & 7
                        if (mask & cc) if mask else cc == 0: ip = (ip + disp) & M32; self.taken += 1
                        else: ip = nxt; self.nottaken += 1
                    else:
                        raise Trap('CTRL op %02x at %08x' % (op, ip))
                    continue
                # COBR
                a = (w >> 19) & 31
                b = r[(w >> 14) & 31]
                if op <= 0x27:
                    mask = op & 7
                    r[a] = 1 if ((mask & cc) if mask else cc == 0) else 0
                    ip = nxt
                    continue
                disp = w & 0x1ffc
                if disp & 0x1000: disp -= 0x2000
                s1 = a if w & 0x2000 else r[a]
                if op == 0x30 or op == 0x37:
                    bit = (b >> (s1 & 31)) & 1
                    taken = bit if op == 0x37 else not bit
                    cc = 2 if taken else 0
                elif op <= 0x36:
                    cc = 4 if s1 < b else (2 if s1 == b else 1)
                    taken = (op & 7) & cc
                else:
                    x = s1 - 0x100000000 if s1 & 0x80000000 else s1
                    y = b - 0x100000000 if b & 0x80000000 else b
                    cc = 4 if x < y else (2 if x == y else 1)
                    mask = op & 7
                    taken = (mask & cc) if mask else False
                    if op == 0x3f: taken = True
                if taken: ip = (ip + disp) & M32; self.taken += 1
                else: ip = nxt; self.nottaken += 1
        finally:
            self.cc = cc; self.ip = ip; self.steps = steps
