#!/usr/bin/env python3
"""Compile R_PointOnSide with a given i960 gcc, run it in i960mini, compare with the C semantics."""
import random, struct, subprocess, sys, json
from pathlib import Path
from i960mini import CPU, s32, M32
here = Path(__file__).resolve().parent
FLAGS = '-std=gnu99 -Os -fno-strict-aliasing -fcommon -mrp -ffreestanding -fno-builtin -mold-align'.split()

def build(prefix, tag, extra=()):
    w = here / 'work'
    o = w / (tag + '.o'); elf = w / (tag + '.elf'); b = w / (tag + '.bin')
    subprocess.run([prefix + 'gcc', *FLAGS, *extra, '-c', str(w / 'point.c'), '-o', str(o)], check=True)
    (w / 'stub.c').write_text('int FixedMul(int a,int b){return 0;}\n')
    subprocess.run([prefix + 'gcc', '-mrp', '-O0', '-c', str(w / 'stub.c'), '-o', str(w / 'stub.o')], check=True)
    subprocess.run([prefix + 'ld', '-Ttext=0x10000', '-e', '_R_PointOnSide', str(o), str(w / 'stub.o'), '-o', str(elf)], check=True)
    subprocess.run([prefix + 'objcopy', '-O', 'binary', '-j', '.text', str(elf), str(b)], check=True)
    syms = {l.split()[-1]: int(l.split()[0], 16) for l in subprocess.check_output([prefix + 'nm', str(elf)], text=True).splitlines() if len(l.split()) == 3}
    (w / (tag + '.dis')).write_text(subprocess.check_output([prefix + 'objdump', '-d', str(o)], text=True))
    return b.read_bytes(), syms

def ref(x, y, nx, ny, ndx, ndy):
    """Exact C semantics of the Doom source on 32-bit ints."""
    if not ndx:
        return int(ndy > 0) if x <= nx else int(ndy < 0)
    if not ndy:
        return int(ndx < 0) if y <= ny else int(ndx > 0)
    dx = s32(x - nx); dy = s32(y - ny)
    if (ndy ^ ndx ^ dx ^ dy) & 0x80000000:
        return 1 if (ndy ^ dx) & 0x80000000 else 0
    fm = lambda a, b: s32((a * b) >> 16)
    left = fm(ndy >> 16, dx); right = fm(dy, ndx >> 16)
    return 0 if right < left else 1

def run(code, syms, v):
    c = CPU(); c.load(0x10000, code)
    def fixedmul(cpu):
        cpu.r[16] = ((s32(cpu.r[16]) * s32(cpu.r[17])) >> 16) & M32
    c.hooks[syms['_FixedMul']] = fixedmul
    x, y, nx, ny, ndx, ndy = v
    node = 0x40000
    c.mem[node:node + 16] = struct.pack('<4i', nx, ny, ndx, ndy)
    c.r[16] = x & M32; c.r[17] = y & M32; c.r[18] = node
    c.r[1] = 0x80000; c.r[31] = 0x80000 - 64
    c.run(syms['_R_PointOnSide'])
    return c.r[16]

def vectors():
    F = 65536
    base = [(0,-160,1792,544,0,-128),(3000,-160,1792,544,0,-128),(1792,-160,1792,544,0,-128),(0,-160,1792,544,0,128),(0,600,2064,272,-128,0),(0,600,2064,272,128,0),(0,100,2064,272,-128,0),(0,100,2064,272,128,0),(0,-160,-2240,384,-64,64)]
    out = [tuple(i * F for i in v) for v in base]
    rnd = random.Random(960)
    for _ in range(200000):
        k = rnd.randrange(4)
        ndx = 0 if k == 0 else rnd.choice([-1, 1]) * rnd.randrange(1, 4096) * F
        ndy = 0 if k == 1 else rnd.choice([-1, 1]) * rnd.randrange(1, 4096) * F
        nx = rnd.randrange(-8192, 8192) * F; ny = rnd.randrange(-8192, 8192) * F
        x = nx + rnd.choice([0, 0, 1, -1, rnd.randrange(-4096 * F, 4096 * F)]); y = ny + rnd.choice([0, 0, 1, -1, rnd.randrange(-4096 * F, 4096 * F)])
        out.append((x, y, nx, ny, ndx, ndy))
    return out

if __name__ == '__main__':
    prefix, tag = sys.argv[1], sys.argv[2]
    extra = sys.argv[3:]
    code, syms = build(prefix, tag, extra)
    vs = vectors(); bad = []
    for i, v in enumerate(vs):
        got = run(code, syms, v); want = ref(*v)
        if got != want:
            bad.append((i, v, got, want))
    r = dict(tag=tag, compiler=prefix, extra_flags=extra, text_bytes=len(code) - 0, vectors=len(vs), first9_fail=[b[0] for b in bad if b[0] < 9], failures=len(bad), sample=[dict(index=b[0], vector=b[1], got=b[2], want=b[3]) for b in bad[:5]])
    (here / 'work' / (tag + '.json')).write_text(json.dumps(r, indent=1))
    print(json.dumps(r))
