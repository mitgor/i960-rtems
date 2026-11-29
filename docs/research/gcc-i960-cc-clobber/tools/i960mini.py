#!/usr/bin/env python3
"""Minimal i960 user-mode interpreter for checking small compiled functions offline.

Scope: REG/COBR/CTRL/MEM integer instructions GCC 3.3.6 emits for plain C.
Not a hardware model. Condition-code rules follow the i960 Jx manual:
  compare(src1, src2): cc = 100b if src1 < src2, 010b if equal, 001b if src1 > src2
  cmpib*/cmpob*: do the same compare, WRITE cc, then branch if (mask & cc)
  bbs/bbc: cc = 010b when the branch is taken, else 000b
  test<cc> dst: dst = 1 if (mask & cc) else 0
Unknown opcodes raise, so silent mis-execution is not possible.
"""
import struct

M32 = 0xffffffff


def s32(v):
    v &= M32
    return v - (1 << 32) if v & 0x80000000 else v


class Trap(Exception):
    pass


class CPU:
    def __init__(self, mem_size=1 << 20):
        self.mem = bytearray(mem_size)
        self.r = [0] * 32          # 0..15 locals (r0 pfp, r1 sp, r2 rip), 16..31 g0..g15
        self.cc = 0
        self.ip = 0
        self.frames = []
        self.hooks = {}            # address -> python callable(cpu)
        self.trace = None
        self.steps = 0

    # memory
    def rd(self, a, n):
        a &= M32
        if a + n > len(self.mem):
            raise Trap('read outside memory %08x' % a)
        return int.from_bytes(self.mem[a:a + n], 'little')

    def wr(self, a, n, v):
        a &= M32
        if a + n > len(self.mem):
            raise Trap('write outside memory %08x' % a)
        self.mem[a:a + n] = (v & ((1 << (8 * n)) - 1)).to_bytes(n, 'little')

    def load(self, addr, data):
        self.mem[addr:addr + len(data)] = data

    @staticmethod
    def cmp(a, b):
        return 4 if a < b else (2 if a == b else 1)

    def do_call(self, target, ret):
        self.r[2] = ret
        self.frames.append(self.r[0:16])
        fp = (self.r[1] + 63) & ~63
        self.r[0:16] = [0] * 16
        self.r[0] = self.r[31]
        self.r[31] = fp
        self.r[1] = fp + 64
        self.ip = target

    def do_ret(self):
        if not self.frames:
            return False
        self.r[31] = self.r[0]
        self.r[0:16] = self.frames.pop()
        self.ip = self.r[2]
        return True

    def ea(self, w, nxt):
        """Return (effective address, next ip)."""
        if not w & 0x1000:                      # MEMA
            off = w & 0xfff
            return (off + (self.r[(w >> 14) & 31] if w & 0x2000 else 0)) & M32, nxt
        mode = (w >> 10) & 0xf
        ab = self.r[(w >> 14) & 31]
        idx = self.r[w & 31] << ((w >> 7) & 7)
        if mode == 4:
            return ab, nxt
        if mode == 7:
            return (ab + idx) & M32, nxt
        disp = self.rd(nxt, 4)
        n2 = nxt + 4
        if mode == 5:
            return (disp + n2) & M32, n2
        if mode == 0xc:
            return disp, n2
        if mode == 0xd:
            return (disp + ab) & M32, n2
        if mode == 0xe:
            return (disp + idx) & M32, n2
        if mode == 0xf:
            return (disp + ab + idx) & M32, n2
        raise Trap('bad MEMB mode %x' % mode)

    def run(self, entry, max_steps=100000):
        self.ip = entry
        while True:
            if self.ip in self.hooks:
                self.hooks[self.ip](self)
                if not self.do_ret():
                    return
                continue
            self.steps += 1
            if self.steps > max_steps:
                raise Trap('step limit')
            ip = self.ip
            w = self.rd(ip, 4)
            op = w >> 24
            nxt = ip + 4
            if self.trace is not None:
                self.trace.append((ip, w, self.cc))
            r = self.r
            if op < 0x20:                                     # CTRL
                disp = w & 0xfffffc
                if disp & 0x800000:
                    disp -= 1 << 24
                tgt = (ip + disp) & M32
                if op == 0x08:
                    self.ip = tgt
                elif op == 0x09:
                    self.do_call(tgt, nxt)
                elif op == 0x0a:
                    if not self.do_ret():
                        return
                elif op == 0x0b:
                    r[30] = nxt
                    self.ip = tgt
                elif 0x10 <= op <= 0x17:
                    mask = op & 7
                    taken = (mask & self.cc) != 0 if mask else self.cc == 0
                    self.ip = tgt if taken else nxt
                else:
                    raise Trap('CTRL op %02x at %08x' % (op, ip))
                continue
            if op < 0x40:                                     # COBR
                a = (w >> 19) & 31
                b = r[(w >> 14) & 31]
                lit = (w >> 13) & 1
                if 0x20 <= op <= 0x27:
                    mask = op & 7
                    r[a] = 1 if ((mask & self.cc) if mask else self.cc == 0) else 0
                    self.ip = nxt
                    continue
                disp = w & 0x1ffc
                if disp & 0x1000:
                    disp -= 1 << 13
                tgt = (ip + disp) & M32
                s1 = a if lit else r[a]
                if op in (0x30, 0x37):
                    bit = (b >> (s1 & 31)) & 1
                    taken = (bit == 1) if op == 0x37 else (bit == 0)
                    self.cc = 2 if taken else 0
                elif 0x31 <= op <= 0x36:
                    self.cc = self.cmp(s1 & M32, b & M32)
                    taken = (op & 7) & self.cc
                elif 0x38 <= op <= 0x3f:
                    self.cc = self.cmp(s32(s1), s32(b))
                    mask = op & 7
                    taken = (mask & self.cc) if mask else False
                    if op == 0x3f:
                        taken = True
                else:
                    raise Trap('COBR op %02x at %08x' % (op, ip))
                self.ip = tgt if taken else nxt
                continue
            if op >= 0x80:                                    # MEM
                reg = (w >> 19) & 31
                addr, nxt = self.ea(w, nxt)
                if op == 0x8c:
                    r[reg] = addr
                elif op == 0x90:
                    r[reg] = self.rd(addr, 4)
                elif op == 0x92:
                    self.wr(addr, 4, r[reg])
                elif op == 0x80:
                    r[reg] = self.rd(addr, 1)
                elif op == 0x82:
                    self.wr(addr, 1, r[reg])
                elif op == 0x88:
                    r[reg] = self.rd(addr, 2)
                elif op == 0x8a:
                    self.wr(addr, 2, r[reg])
                elif op == 0xc0:
                    v = self.rd(addr, 1)
                    r[reg] = (v - 256 if v & 0x80 else v) & M32
                elif op == 0xc8:
                    v = self.rd(addr, 2)
                    r[reg] = (v - 65536 if v & 0x8000 else v) & M32
                elif op == 0xc2:
                    self.wr(addr, 1, r[reg])
                elif op == 0xca:
                    self.wr(addr, 2, r[reg])
                elif op == 0x98:
                    r[reg] = self.rd(addr, 4)
                    r[reg + 1] = self.rd(addr + 4, 4)
                elif op == 0x9a:
                    self.wr(addr, 4, r[reg])
                    self.wr(addr + 4, 4, r[reg + 1])
                elif op == 0x84:
                    self.ip = addr
                    continue
                elif op == 0x85:
                    r[reg] = nxt
                    self.ip = addr
                    continue
                elif op == 0x86:
                    self.do_call(addr, nxt)
                    continue
                else:
                    raise Trap('MEM op %02x at %08x' % (op, ip))
                self.ip = nxt
                continue
            # REG
            o = (op << 4) | ((w >> 7) & 0xf)
            d = (w >> 19) & 31
            f2 = (w >> 14) & 31
            f1 = w & 31
            s1 = f1 if (w >> 11) & 1 else r[f1]
            s2 = f2 if (w >> 12) & 1 else r[f2]
            res = None
            if o == 0x590 or o == 0x591:
                res = s2 + s1
            elif o == 0x592 or o == 0x593:
                res = s2 - s1
            elif o == 0x5cc:
                res = s1
            elif o == 0x5dc:
                r[d] = s1 & M32
                r[d + 1] = (0 if (w >> 11) & 1 else r[f1 + 1])
            elif o == 0x581:
                res = s2 & s1
            elif o == 0x582:
                res = s2 & ~s1
            elif o == 0x584:
                res = ~s2 & s1
            elif o == 0x586:
                res = s2 ^ s1
            elif o == 0x587:
                res = s2 | s1
            elif o == 0x588:
                res = ~(s2 | s1)
            elif o == 0x589:
                res = ~(s2 ^ s1)
            elif o == 0x58a:
                res = ~s1
            elif o == 0x58b:
                res = s2 | ~s1
            elif o == 0x58d:
                res = ~s2 | s1
            elif o == 0x58e:
                res = ~(s2 & s1)
            elif o == 0x580:
                res = s2 ^ (1 << (s1 & 31))
            elif o == 0x583:
                res = s2 | (1 << (s1 & 31))
            elif o == 0x58c:
                res = s2 & ~(1 << (s1 & 31))
            elif o == 0x598:
                res = (s2 & M32) >> s1 if s1 < 32 else 0
            elif o == 0x59b:
                res = s32(s2) >> min(s1, 31)
            elif o == 0x59c or o == 0x59e:
                res = s2 << s1 if s1 < 32 else 0
            elif o == 0x5a0:
                self.cc = self.cmp(s1 & M32, s2 & M32)
            elif o == 0x5a1:
                self.cc = self.cmp(s32(s1), s32(s2))
            elif o == 0x5ae:
                self.cc = 2 if (s2 >> (s1 & 31)) & 1 else 0
            elif o == 0x670:
                p = (s1 & M32) * (s2 & M32)
                r[d] = p & M32
                r[d + 1] = (p >> 32) & M32
            elif o == 0x701 or o == 0x741:
                res = s32(s2) * s32(s1)
            elif o == 0x70b:
                res = (s2 & M32) // (s1 & M32)
            elif o == 0x74b:
                a, b = s32(s2), s32(s1)
                res = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
            elif 0x780 <= o <= 0x7ff and (o & 0xf) == 4:      # sel<cc>
                mask = (o >> 4) & 7
                res = s2 if ((mask & self.cc) if mask else self.cc == 0) else s1
            else:
                raise Trap('REG op %03x at %08x' % (o, ip))
            if res is not None:
                r[d] = res & M32
            self.ip = nxt
