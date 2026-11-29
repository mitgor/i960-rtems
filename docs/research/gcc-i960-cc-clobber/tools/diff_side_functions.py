#!/usr/bin/env python3
"""Differential test of the other Doom side-test functions the hazard scanner flags.
Runs the real object code (stock -Os, patched -Os, stock -O0) in i960mini on identical inputs."""
import json, random, struct, subprocess, sys
from pathlib import Path
from i960mini import CPU, s32, M32
here = Path(__file__).resolve().parent; W = here / 'work'
T = sys.argv[1]  # toolchain dir containing stock/ and patched/
P = T + '/stock/bin/i960-coff-'
CASES = {'_P_PointOnLineSide': ('p_maputl', 'line'), '_P_PointOnDivlineSide': ('p_maputl', 'div'),
         '_P_DivlineSide': ('p_sight', 'div'), '_R_PointOnSegSide': ('r_main', 'seg'), '_R_PointOnSide': ('r_main', 'div')}
def stub(obj):
    # define every undefined symbol of the object so it links; only FixedMul is ever reached (hooked in Python)
    und = sorted({l.split()[-1] for v in ('doom-Os-stock', 'doom-Os-patched', 'doom-O0-stock')
                  for l in subprocess.check_output([P + 'nm', '-u', str(W / v / (obj + '.o'))], text=True).splitlines() if l.split()})
    c = W / ('stub-%s.c' % obj)
    c.write_text(''.join('int %s(void){return 0;}\n' % n.lstrip('_') if n != '_FixedMul' else 'int FixedMul(int a,int b){return 0;}\n' for n in und))
    o = c.with_suffix('.o')
    subprocess.run([P + 'gcc', '-mrp', '-O0', '-w', '-c', str(c), '-o', str(o)], check=True)
    return o

def load(variant, obj, sym):
    elf = W / ('%s-%s-%s.elf' % (variant, obj, sym)); b = elf.with_suffix('.bin')
    subprocess.run([P + 'ld', '-Ttext=0x10000', '-Tdata=0x60000', '-e', sym,
                    str(W / variant / (obj + '.o')), str(stub(obj)), '-o', str(elf)], check=True)
    subprocess.run([P + 'objcopy', '-O', 'binary', '-j', '.text', str(elf), str(b)], check=True)
    syms = {l.split()[-1]: int(l.split()[0], 16) for l in subprocess.check_output([P + 'nm', str(elf)], text=True).splitlines() if len(l.split()) == 3}
    return b.read_bytes(), syms

def call(code, syms, sym, kind, v):
    x, y, ax, ay, dx, dy = v
    c = CPU(); c.load(0x10000, code)
    c.hooks[syms['_FixedMul']] = lambda cpu: cpu.r.__setitem__(16, ((s32(cpu.r[16]) * s32(cpu.r[17])) >> 16) & M32)
    base = 0x40000
    if kind == 'div':
        c.mem[base:base + 16] = struct.pack('<4i', ax, ay, dx, dy)
    else:
        v1, v2 = 0x41000, 0x41010
        c.mem[v1:v1 + 8] = struct.pack('<2i', ax, ay)
        c.mem[v2:v2 + 8] = struct.pack('<2i', s32(ax + dx), s32(ay + dy))
        c.mem[base:base + 16] = struct.pack('<2I2i', v1, v2, dx, dy)
    c.r[16] = x & M32; c.r[17] = y & M32; c.r[18] = base; c.r[1] = 0x80000; c.r[31] = 0x80000 - 64
    c.run(syms[sym]); return c.r[16]

rnd = random.Random(1960); F = 65536; vs = []
for _ in range(60000):
    k = rnd.randrange(4)
    dx = 0 if k == 0 else rnd.choice([-1, 1]) * rnd.randrange(1, 2048) * F
    dy = 0 if k == 1 else rnd.choice([-1, 1]) * rnd.randrange(1, 2048) * F
    ax = rnd.randrange(-4096, 4096) * F; ay = rnd.randrange(-4096, 4096) * F
    vs.append((ax + rnd.choice([0, 1, -1, rnd.randrange(-2048 * F, 2048 * F)]), ay + rnd.choice([0, 1, -1, rnd.randrange(-2048 * F, 2048 * F)]), ax, ay, dx, dy))
out = []
for sym, (obj, kind) in CASES.items():
    imgs = {v: load(v, obj, sym) for v in ('doom-Os-stock', 'doom-Os-patched', 'doom-O0-stock')}
    bad = {'doom-Os-stock': 0, 'doom-Os-patched': 0}; first = None; nonaxis = 0
    for v in vs:
        want = call(*imgs['doom-O0-stock'], sym, kind, v)
        for k in bad:
            got = call(*imgs[k], sym, kind, v)
            if got != want:
                bad[k] += 1
                if k == 'doom-Os-stock' and v[4] and v[5]:
                    nonaxis += 1
                if first is None and k == 'doom-Os-stock':
                    first = dict(vector=v, stock_Os=got, O0=want)
    out.append(dict(function=sym, object=obj + '.o', vectors=len(vs), stock_Os_mismatches=bad['doom-Os-stock'],
                    patched_Os_mismatches=bad['doom-Os-patched'], stock_Os_mismatches_not_axis_aligned=nonaxis, first_stock_mismatch=first))
    print(json.dumps(out[-1]), flush=True)
(W / 'side-functions-differential.json').write_text(json.dumps(out, indent=1))
