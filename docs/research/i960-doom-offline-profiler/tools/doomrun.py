#!/usr/bin/env pypy3
"""Run the project's linked i960 Doom platform image (doom-platform.o) in the interpreter.

usage: doomrun.py --image doom-platform.o --ld i960-elf-ld --nm i960-elf-nm --wad freedoom1.wad
                  --out OUT.json [--frames N] [--warm K] [--cache] [--keys SCRIPT] [--dump-frame DIR]

The image is relinked at 0x100000 and entered at doom_engine_entry() with a
doom_runtime_checkpoint API whose callbacks are host hooks. Counters cover frames
(K, N]; earlier frames (start-up and warm-up) are excluded.
Key script: comma list of FRAME:+KEY or FRAME:-KEY with DoomGeneric key codes (decimal).
"""
import argparse, json, struct, subprocess, sys, time, hashlib, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i960fast import CPU, Trap, Stop, M32

p = argparse.ArgumentParser()
p.add_argument('--image', required=True); p.add_argument('--ld', required=True); p.add_argument('--nm', required=True)
p.add_argument('--wad', required=True); p.add_argument('--out', required=True)
p.add_argument('--frames', type=int, default=40); p.add_argument('--warm', type=int, default=8)
p.add_argument('--cache', action='store_true'); p.add_argument('--keys', default='')
p.add_argument('--dump-frame', default=None); p.add_argument('--max-steps', type=int, default=20_000_000_000)
p.add_argument('--max-read', type=int, default=65536, help='runtime API max_read: 4096 or 65536')
p.add_argument('--bal-rewrite', action='store_true', help='rewrite callx to leaf procedures into bal to their .lf entry (needs the leaf-return compiler fix)')
p.add_argument('--dump-da', action='store_true', help='write GCC 3.3 .da arc profiles from the instrumented image')
p.add_argument('--line-fill', action='store_true', help='data-cache miss validates the whole 16-byte line')
p.add_argument('--multi-valid', action='store_true', help='ldl/ldt/ldq validate all the words they read in the data cache')
p.add_argument('--jx', action='store_true', help='data cache as the Jx manual describes it: ldl/ldt/ldq validate every word, word stores allocate (write-allocate)')
p.add_argument('--sdram', action='store_true', help='count SDRAM page misses: one open 1 KiB page per 4 MiB leaf (RM/RN/RS memory controller, 32-bit data bus)')
p.add_argument('--sdram-offset', type=lambda x: int(x, 0), default=0x100000, help='address that maps to the start of a leaf')
p.add_argument('--sdram-leaf', type=int, default=22)
p.add_argument('--sdram-layout', default='', help='leaf per category instead of by address, e.g. code=0,static=0,stack=0,heap=0,screen=1,slot=1 (set at the first frame)')
p.add_argument('--pin-stack', action='store_true', help='treat the stack as outside the data cache and count its loads and stores (window keys pin_loads, pin_stores)')
p.add_argument('--extra-obj', default=None, help='object linked after the image (test shims)')
p.add_argument('--entry', default='_doom_engine_entry', help='symbol to start at; it receives the runtime API pointer')
p.add_argument('--graceful', action='store_true', help='at the frame limit ask the engine to stop and let it return instead of halting the interpreter')
p.add_argument('--peek', default='', help='comma-separated symbols whose first word is reported after the run')
p.add_argument('--dump-range', default='', help='ADDR:BYTES:FILE written after the run')
p.add_argument('--poke', default='', help='preset 32-bit words before the run, ADDR=VALUE,... (to stand in for device registers)')
p.add_argument('--store-valid', action='store_true', help='a store to a line already in the cache validates its word')
p.add_argument('--phase-functions', action='store_true', help='attribute instruction and miss counts to functions separately per render phase (slower)')
p.add_argument('--trailers', default=None, help='write the 512-byte frame trailer (offset 65024) of every frame to this JSON file')
p.add_argument('--callers', default='', help='comma list of functions whose callers (and first three arguments) are tallied')
p.add_argument('--insn-profile', default='', help='comma list of functions whose per-instruction counts and read misses are written to the result')
p.add_argument('--pin', default=None, help='file listing data symbols modelled as on-chip data RAM')
p.add_argument('--dcache-lines', type=int, default=256); p.add_argument('--icache-sets', type=int, default=512)
a = p.parse_args()

VBSYM = '_I_VideoBuffer'; TEXT = 0x100000; MEM = 48 << 20; HEAP = 0x1000000; STACK = 0x0f00000
elf = a.out + '.elf'
subprocess.run([a.ld, '-Ttext=0x%x' % TEXT, '-e', '_doom_engine_entry', '-o', elf, a.image] + ([a.extra_obj] if a.extra_obj else []), check=True)
d = open(elf, 'rb').read()
phoff, = struct.unpack_from('<I', d, 28); phentsize, phnum = struct.unpack_from('<HH', d, 42)
segs = [struct.unpack_from('<8I', d, phoff + i * phentsize) for i in range(phnum)]
syms = []
for l in subprocess.check_output([a.nm, '-n', elf], universal_newlines=True).splitlines():
    q = l.split()
    if len(q) == 3: syms.append((int(q[0], 16), q[1], q[2]))
sym = {n: v for v, t, n in syms}
tend = max(v for v, t, n in syms if t in 'tT') + 0x4000
cpu = CPU(MEM, TEXT, tend - TEXT)
for t, off, va, pa, fsz, msz, fl, al in segs:
    if t == 1 and fsz: cpu.mem[va:va + fsz] = d[off:off + fsz]
bal_sites = 0
if a.bal_rewrite:
    lf = {}
    for v, t, n in syms:
        if n.endswith('.lf') and ('_' + n[:-3]) in sym: lf[sym['_' + n[:-3]]] = v
    for ip in range(TEXT, tend, 4):
        if cpu.rd32(ip) == 0x86003000 and cpu.rd32(ip + 4) in lf:
            cpu.wr32(ip, 0x0b000000 | ((lf[cpu.rd32(ip + 4)] - ip) & 0xfffffc)); cpu.wr32(ip + 4, 0x5c801610); bal_sites += 1
    print('bal rewrite: %d leaf entries, %d call sites rewritten' % (len(lf), bal_sites))
wad = open(a.wad, 'rb').read()

state = dict(heap=HEAP, ms=1000, frames=0, allocs=[], reads=0, read_bytes=0, t0=time.time(), base=None, per_frame=[], last_steps=0)
keys = {}
for item in filter(None, a.keys.split(',')):
    f, k = item.split(':'); keys.setdefault(int(f), []).append((1 if k[0] == '+' else 0, int(k[1:])))
pending = []

def ret(c, v): c.r[16] = v & M32
def h_alloc(c):
    n = c.r[16]; pth = state['heap']; state['heap'] = (pth + n + 63) & ~63
    if state['heap'] > MEM - 65536: raise Trap('guest heap exhausted')
    state['allocs'].append(n); ret(c, pth)
def h_release(c): pass
def h_ticks(c): ret(c, state['ms'])
def h_read(c):
    fid, off, buf, n = c.r[16], c.r[17], c.r[18], c.r[19]
    chunk = wad[off:off + n]; c.mem[buf:buf + len(chunk)] = chunk
    state['reads'] += 1; state['read_bytes'] += len(chunk); ret(c, len(chunk))
def h_one(c): ret(c, 1)
def h_zero(c): ret(c, 0)
def h_wait(c): state['ms'] += c.r[16]; ret(c, 0)
def snapshot(c):
    return dict(pin_loads=c.pin_loads, pin_stores=c.pin_stores, pg_rd=c.pg_rd, pg_wr=c.pg_wr, pg_if=c.pg_if, bus_rd=c.bus_rd, bus_wr=c.bus_wr, bus_if=c.bus_if, stores_sub=c.stores_sub, stores_far=c.stores_far, taken=c.taken, nottaken=c.nottaken, steps=c.steps, calls=c.calls, rets=c.rets, loads=c.loads, stores=c.stores, imiss=c.imiss, dmiss_rd=c.dmiss_rd,
                dmiss_wr=c.dmiss_wr, rc_spill=c.rc_spill, rc_fill=c.rc_fill)
def h_mark(c):
    stage = c.r[16]
    if stage == 101:
        if pending:
            pr, k = pending.pop(0); ret(c, 2 + (pr << 8) + k)
        else: ret(c, 1)
        return
    if stage == 100:
        state['frames'] += 1; f = state['frames']; frame = c.r[17]
        if a.sdram_layout.startswith('card') and f == 1:
            # AcceleRAID arena packing: image at c0810000, the engine's allocations after a 900,000-byte engine block, stack in the kernel's leaf
            for q in range(TEXT >> 10, HEAP >> 10): c.sd_tab[q] = (0xc0810000 + (q << 10) - TEXT) >> 22
            for q in range((STACK - (1 << 20)) >> 10, HEAP >> 10): c.sd_tab[q] = 0xc0700000 >> 22
            for q in range(HEAP >> 10, MEM >> 10): c.sd_tab[q] = (0xc08ec000 + (q << 10) - HEAP) >> 22
            vb = c.rd32(sym[VBSYM]); state['layout_note'] = dict(screen_card_addr=hex(0xc08ec000 + vb - HEAP), slot_card_addr=hex(0xc08ec000 + frame - HEAP))
            if a.sdram_layout == 'card-screen':
                other = 0xc0c00000 >> 22 if c.sd_tab[vb >> 10] == 0xc0800000 >> 22 else 0xc0800000 >> 22
                for q in range(vb >> 10, (vb + 64000 + 1023) >> 10): c.sd_tab[q] = other
            c.sd_open.clear()
        elif a.sdram_layout and '=' in a.sdram_layout and f <= 2:
            lay = dict((k, int(v)) for k, v in (x.split('=') for x in a.sdram_layout.split(',')))
            def setp(lo, hi, leaf):
                for q in range(lo >> 10, (hi + 1023) >> 10): c.sd_tab[q] = leaf
            if f == 1:
                setp(TEXT, tend, lay['code']); setp(tend, STACK - (1 << 20), lay['static']); setp(STACK - (1 << 20), HEAP, lay['stack']); setp(HEAP, MEM, lay['heap'])
                vb = c.rd32(sym[VBSYM]); setp(vb & ~1023, vb + 64000, lay['screen']); c.sd_open.clear()
            setp(frame & ~1023, frame + 65536, lay['slot'])
        h = hashlib.sha256(bytes(c.mem[frame:frame + 64000])).hexdigest()[:16]
        state['per_frame'].append(dict(frame=f, steps=c.steps - state['last_steps'], hash=h)); state['last_steps'] = c.steps
        if a.trailers: state.setdefault('trailers', []).append([cpu.rd32(frame + 65024 + 4 * q) for q in range(24)])
        pending.extend(keys.get(f, []))
        if a.dump_frame:
            os.makedirs(a.dump_frame, exist_ok=True)
            open(os.path.join(a.dump_frame, 'frame%04d.bin' % f), 'wb').write(bytes(c.mem[frame:frame + 64000 + 768]))
        if f == a.warm:
            for i in range(len(c.cnt)): c.cnt[i] = 0; c.dmiss[i] = 0
            c.maxdepth = c.depth; state['base'] = snapshot(c); state['base_depth'] = c.depth
            if a.cache: c.cache = True
        if f >= a.frames:
            if not a.graceful: raise Stop()
            state['stop'] = 1; ret(c, 0xffffffff); return
    ret(c, 1)

PH = ['other', 'bsp_walls', 'planes', 'masked']
phase = dict(cur=0, last=None, acc=[dict() for _ in PH])
def pstate(c): return dict(pg_rd=c.pg_rd, pg_wr=c.pg_wr, pg_if=c.pg_if, sub=c.stores_sub, far=c.stores_far, steps=c.steps, loads=c.loads, stores=c.stores, miss=c.dmiss_rd, calls=c.calls, imiss=c.imiss)
def switch(c, new):
    now = pstate(c)
    if a.phase_functions and state['base'] is not None:
        pc = phase.setdefault('pc', [[0] * len(c.cnt) for _ in PH]); pm = phase.setdefault('pm', [[0] * len(c.cnt) for _ in PH])
        lc = phase.get('lc'); lm = phase.get('lm')
        if lc is not None:
            tc = pc[phase['cur']]; tm = pm[phase['cur']]; cn = c.cnt; dmm = c.dmiss
            for i in range(len(cn)):
                dlt = cn[i] - lc[i]
                if dlt: tc[i] += dlt; tm[i] += dmm[i] - lm[i]
        phase['lc'] = c.cnt[:]; phase['lm'] = c.dmiss[:]
    if phase['last'] is not None and state['base'] is not None:
        acc = phase['acc'][phase['cur']]
        for k in now: acc[k] = acc.get(k, 0) + now[k] - phase['last'][k]
    phase['last'] = now; phase['cur'] = new
def w_view(c): switch(c, 1)
def w_planes(c): switch(c, 2)
def w_masked(c): switch(c, 3)
def w_net(c):
    if phase['cur'] == 3: switch(c, 0)
for n, fn in (('_R_RenderPlayerView', w_view), ('_R_DrawPlanes', w_planes), ('_R_DrawMasked', w_masked), ('_NetUpdate', w_net)):
    if n in sym: cpu.watch[sym[n]] = fn
import bisect as _bis
_fa = None
callers = {}
def mk_caller(nm):
    def w(c):
        global _fa
        if state['base'] is None: return
        if _fa is None:
            _fa = sorted((v, n) for v, t, n in syms if t in 'tT' and not n.endswith('.lf') and not n.startswith(('L', '.')) and 'nlL' not in n)
        rip = c.frames[-1][2] if c.frames else 0
        fn = _fa[_bis.bisect_right([v for v, n in _fa], rip) - 1][1] if rip else '?'
        d = callers.setdefault(nm, {}).setdefault(fn, [0, 0])
        d[0] += 1; d[1] += c.r[18]
    return w
for nm in filter(None, a.callers.split(',')):
    if nm in sym and sym[nm] not in cpu.watch: cpu.watch[sym[nm]] = mk_caller(nm)
def h_stopping(c): ret(c, state.get('stop', 0))
hooks = [h_alloc, h_release, h_ticks, h_read, h_one, h_wait, h_stopping, h_mark]
for i, fn in enumerate(hooks): cpu.hooks[MEM + 16 * i] = fn
H = lambda i: MEM + 16 * i
API = 0x8000
io = [0x31545244, 0x00010001, 96, 15, 4, 1, 8 << 20, a.max_read, 1, len(wad)] + [0] * 8 + [H(0), H(1), H(2), H(3), 0, 0]
owned = [0x3252444f, 0x00020001, 144, 15, H(4), H(5), H(6), 0]
chk = [H(7), 0, 0, 0]
for i, v in enumerate(io + owned + chk): cpu.wr32(API + 4 * i, v)
cpu.dc_lines = a.dcache_lines; cpu.ic_sets = a.icache_sets
cpu.word_valid = not a.line_fill; cpu.store_valid = a.store_valid; cpu.multi_valid = a.multi_valid or a.jx; cpu.store_alloc = a.jx; cpu.sdram = a.sdram; cpu.sd_tab = [max(0, (i << 10) - a.sdram_offset) >> a.sdram_leaf for i in range(MEM >> 10)]
cpu.mmio = lambda addr: 0
for item in filter(None, a.poke.split(',')):
    pa, pv = (int(x, 0) for x in item.split('=')); cpu.mem[pa:pa + 4] = pv.to_bytes(4, 'little')
if a.warm == 0:
    state['base'] = snapshot(cpu); state['base_depth'] = 0; cpu.cache = a.cache; phase['last'] = pstate(cpu)
cpu.r[16] = API; cpu.r[1] = STACK; cpu.r[31] = STACK - 64
dsyms = sorted((v, n) for v, t, n in syms if t in 'dDbBcCrR' and not n.startswith(('L', '.')))
dsize = {n: (dsyms[i + 1][0] - v if i + 1 < len(dsyms) else 4) for i, (v, n) in enumerate(dsyms)}
pinned_syms = []
if a.pin_stack:
    for l in range((STACK - (1 << 20)) >> 4, (STACK + 65536) >> 4): cpu.pinned[l] = 1
if a.pin:
    for n in open(a.pin).read().split():
        if n in sym:
            for l in range(sym[n] >> 4, ((sym[n] + dsize.get(n, 4) - 1) >> 4) + 1): cpu.pinned[l] = 1
            pinned_syms.append(n)
status = 'returned'
try:
    cpu.run(sym[a.entry], a.max_steps)
    status = 'returned g0=%08x' % cpu.r[16]
except Stop: status = 'stopped at frame limit'
except Trap as e: status = 'trap: %s (ip %08x, %d frames)' % (e, cpu.ip, state['frames'])

if a.dump_da:
    def enc(v, n):
        neg = v < 0; v = abs(v); b = bytearray(n)
        for i in range(n): b[i] = v & (127 if i == n - 1 else 255); v >>= 8
        if neg: b[n - 1] |= 128
        return bytes(b)
    def gstr(sv):
        t = sv + b'\0'; pad = (4 - (len(t) & 3)) & 3
        return enc(-1, 4) + enc(len(sv), 4) + t + b'\0' * pad + enc(-1, 4)
    objs = []
    for v, t, n in syms:
        if not n.endswith('LPBX0'): continue
        fname = cpu.cstr(cpu.rd32(v + 4)).decode(); cp = cpu.rd32(v + 8); nc = cpu.rd32(v + 12); fi = cpu.rd32(v + 24)
        counts = [cpu.rd32(cp + 8 * i) | (cpu.rd32(cp + 8 * i + 4) << 32) for i in range(nc)]
        fns = []
        while cpu.rd32(fi + 4) != M32:
            fns.append((cpu.rd32(fi), cpu.rd32(fi + 4), cpu.cstr(cpu.rd32(fi + 8)))); fi += 12
        objs.append((fname, counts, fns))
    parcs = sum(len(c) for f, c, x in objs); psum = sum(sum(c) for f, c, x in objs); pmax = max([max(c) for f, c, x in objs if c] or [0])
    for fname, counts, fns in objs:
        out_b = enc(-123, 4) + enc(len(fns), 4) + enc(40, 4) + enc(parcs, 4) + enc(psum, 8) + enc(pmax, 8) + enc(len(counts), 4) + enc(sum(counts), 8) + enc(max(counts or [0]), 8)
        k = 0
        for chk, arcs, name in fns:
            if chk & 0x80000000: chk -= 1 << 32
            out_b += gstr(name) + enc(chk, 4) + enc(arcs, 4)
            for i in range(arcs): out_b += enc(counts[k], 8); k += 1
        if '//' in fname: fname = fname[fname.index('//') + 1:]   # GCC 3.3 prefixes the compile directory even to absolute paths
        open(fname, 'wb').write(out_b)
    print('wrote %d .da files, %d arcs, %d counted transitions' % (len(objs), parcs, psum))
# attribute counters to functions
import re
LOCAL = re.compile(r'^(_doom_nl)?(L|Li960R|LC|LP)\d+$')
funcs = sorted((v, n) for v, t, n in syms if t in 'tT' and not n.startswith('.') and not LOCAL.match(n) and not n.endswith('.lf') and TEXT <= v < tend)
res = []
for i, (v, n) in enumerate(funcs):
    e = funcs[i + 1][0] if i + 1 < len(funcs) else tend
    lo = (v - TEXT) >> 2; hi = (e - TEXT) >> 2
    s = sum(cpu.cnt[lo:hi])
    if s: res.append(dict(name=n, insns=s, entries=cpu.cnt[lo], size=e - v, dmiss=sum(cpu.dmiss[lo:hi])))
# Cycle-cost model fitted to the AcceleRAID 160 cache_bench timings (10 ns cycles): see CALIBRATION in the report.
COST = dict(reg=1.0, branch=2.0, lda=1.0, load_hit=8.0, load_miss=35.0, store_lo=7.0, store_hi=17.0, call=2.0)
LOADS = (0x80, 0x88, 0x90, 0x98, 0xa0, 0xb0, 0xc0, 0xc8); STORES = (0x82, 0x8a, 0x92, 0x9a, 0xa2, 0xb2, 0xc2, 0xca)
def klass(wd):
    op = wd >> 24
    if op >= 0x80: return 'load' if op in LOADS else ('store' if op in STORES else ('lda' if op == 0x8c else 'call'))
    if op < 0x40: return 'call' if op in (0x09, 0x0a) else 'branch'
    return 'reg'
def cyc(nreg, nbr, nlda, nload, nstore, ncall, miss, hi):
    return (nreg * COST['reg'] + nbr * COST['branch'] + nlda * COST['lda'] + (nload - miss) * COST['load_hit'] + miss * COST['load_miss']
            + nstore * (COST['store_hi'] if hi else COST['store_lo']) + ncall * COST['call'])
for x in res:
    v = sym[x['name']]; lo = (v - TEXT) >> 2; k = dict(reg=0, branch=0, lda=0, load=0, store=0, call=0)
    for i in range(lo, lo + x['size'] // 4):
        if cpu.cnt[i]: k[klass(cpu.rd32(TEXT + 4 * i))] += cpu.cnt[i]
    sub = sum(cpu.cnt[i] for i in range(lo, lo + x['size'] // 4) if cpu.cnt[i] and (cpu.rd32(TEXT + 4 * i) >> 24) in (0x82, 0x8a, 0xc2, 0xca))
    x.update(loads=k['load'], stores=k['store'], stores_sub=sub, branches=k['branch'])
    x['cycles_lo'] = cyc(k['reg'], k['branch'], k['lda'], k['load'], k['store'], k['call'], x['dmiss'], False)
    x['cycles_hi'] = cyc(k['reg'], k['branch'], k['lda'], k['load'], k['store'], k['call'], x['dmiss'], True)
res.sort(key=lambda x: -x['cycles_lo'])
end = snapshot(cpu); base = state['base'] or {k: 0 for k in end}
win = {k: end[k] - base[k] for k in end}
nfr = max(1, state['frames'] - a.warm)
out = dict(status=status, frames=state['frames'], warm=a.warm, window_frames=nfr, total_steps=cpu.steps, window=win,
           per_frame_window={k: v / nfr for k, v in win.items()}, max_depth=cpu.maxdepth,
           startup_steps=state['per_frame'][0]['steps'] if state['per_frame'] else None,
           layout_note=state.get('layout_note'), peek={n: cpu.rd32(sym[n]) for n in filter(None, a.peek.split(','))}, returned=cpu.r[16], max_frame_pointer=cpu.maxfp, wad_reads=state['reads'], wad_bytes=state['read_bytes'], guest_heap=state['heap'] - HEAP, allocs=len(state['allocs']),
           cache_model=dict(enabled=a.cache, line_fill=a.line_fill, store_valid=a.store_valid, multi_valid=a.multi_valid or a.jx, store_alloc=a.jx, sdram=a.sdram, dcache_bytes=a.dcache_lines * 16, icache_bytes=a.icache_sets * 32),
           per_frame=state['per_frame'], functions=res[:120], host_seconds=time.time() - state['t0'],
           image_sha256=hashlib.sha256(open(a.image, 'rb').read()).hexdigest(), wad_sha256=hashlib.sha256(wad).hexdigest())
# attribute data-cache read misses to data symbols and regions
dm = []
import bisect
dv = [v for v, n in dsyms]; bss_end = max(dv) + 0x10000 if dv else 0
region = dict(heap=0, stack=0, other=0); persym = {}
for l, c in enumerate(cpu.dline):
    if not c: continue
    ad = l << 4
    if ad >= HEAP: region['heap'] += c
    elif STACK - 0x80000 <= ad < STACK + 0x10000: region['stack'] += c
    elif dv and dv[0] <= ad < bss_end:
        n = dsyms[bisect.bisect_right(dv, ad + 15) - 1][1]; persym[n] = persym.get(n, 0) + c
    else: region['other'] += c
dm = sorted(([n, c / nfr, dsize.get(n, 4)] for n, c in persym.items()), key=lambda z: -z[1])
out['dmiss_regions_per_frame'] = dict({k: v / nfr for k, v in region.items()}, static_data=sum(persym.values()) / nfr)
out['dmiss_symbols_per_frame'] = dm[:150]
out['pinned'] = dict(symbols=pinned_syms, bytes=sum(dsize.get(n, 4) for n in pinned_syms), loads_per_frame=cpu.pin_loads / nfr, stores_per_frame=cpu.pin_stores / nfr)
ipro = {}
for fn in filter(None, a.insn_profile.split(',')):
    if fn not in sym: continue
    v = sym[fn]; e = min(x for x, n in funcs if x > v) if any(x > v for x, n in funcs) else tend
    dis = subprocess.check_output([a.nm.replace('-nm', '-objdump'), '-d', '--start-address=0x%x' % v, '--stop-address=0x%x' % e, elf], universal_newlines=True).splitlines()
    rows = []
    for l in dis:
        q = l.split('\t')
        if len(q) >= 3 and q[0].strip().endswith(':'):
            try: ad = int(q[0].strip()[:-1], 16)
            except ValueError: continue
            i = (ad - TEXT) >> 2
            if cpu.cnt[i]: rows.append(dict(addr='%x' % ad, text=' '.join(q[2:]).strip(), count=cpu.cnt[i] / nfr, read_miss=cpu.dmiss[i] / nfr))
    ipro[fn] = rows
out['insn_profile'] = ipro
switch(cpu, 0)
ph = {}
for i, nme in enumerate(PH):
    acc = phase['acc'][i]
    if not acc: continue
    other = acc['steps'] - acc['loads'] - acc['stores']
    lo = other * 1.25 + (acc['loads'] - acc['miss']) * 8 + acc['miss'] * 35 + acc['stores'] * 7
    hi = lo + acc['stores'] * 10
    ph[nme] = dict({k: v / nfr for k, v in acc.items()}, est_ms_lo=lo / nfr / 1e5, est_ms_hi=hi / nfr / 1e5)
if a.phase_functions and 'pc' in phase:
    pf = {}
    for pi, nme in enumerate(PH):
        rows = []
        for i, (v, n) in enumerate(funcs):
            e = funcs[i + 1][0] if i + 1 < len(funcs) else tend
            lo = (v - TEXT) >> 2; hi = (e - TEXT) >> 2
            ins = sum(phase['pc'][pi][lo:hi])
            if ins:
                k = dict(reg=0, branch=0, lda=0, load=0, store=0, call=0)
                for q in range(lo, hi):
                    if phase['pc'][pi][q]: k[klass(cpu.rd32(TEXT + 4 * q))] += phase['pc'][pi][q]
                ms = sum(phase['pm'][pi][lo:hi])
                rows.append(dict(name=n, insns=ins / nfr, loads=k['load'] / nfr, stores=k['store'] / nfr, miss=ms / nfr,
                                 est_ms_lo=cyc(k['reg'], k['branch'], k['lda'], k['load'], k['store'], k['call'], ms, False) / nfr / 1e5))
        pf[nme] = sorted(rows, key=lambda r: -r['est_ms_lo'])[:40]
    out['phase_functions'] = pf
out['callers'] = {k: sorted(([fn, v[0] / nfr, v[1] / nfr] for fn, v in d.items()), key=lambda z: -z[2]) for k, d in callers.items()}
out['phases_per_frame'] = ph; out['cost_model'] = COST
out['est_ms_per_frame'] = [sum(x['cycles_lo'] for x in res) / nfr / 1e5, sum(x['cycles_hi'] for x in res) / nfr / 1e5]
if a.dump_range:
    da, dn, df = a.dump_range.split(':'); open(df, 'wb').write(bytes(cpu.mem[int(da, 0):int(da, 0) + int(dn, 0)]))
if a.trailers: json.dump(state.get('trailers', []), open(a.trailers, 'w'))
json.dump(out, open(a.out, 'w'), indent=1)
print(status, '| frames', state['frames'], '| steps %.3e' % cpu.steps, '| %.1f s' % out['host_seconds'], '| %.1f MIPS' % (cpu.steps / out['host_seconds'] / 1e6))
print('per frame in window:', {k: round(v, 1) for k, v in out['per_frame_window'].items()})
tot = sum(x['insns'] for x in res) or 1
ct = sum(x['cycles_lo'] for x in res) or 1
print('estimated ms/frame at 100 MHz: %.1f to %.1f' % tuple(out['est_ms_per_frame']))
print('D-miss regions/frame:', {k: round(v) for k, v in out['dmiss_regions_per_frame'].items()}, '| pinned', out['pinned']['bytes'], 'bytes')
for k, v in ph.items(): print('  phase %-10s %8.0f insns %7.0f loads %7.0f miss %7.0f stores  est %.1f-%.1f ms' % (k, v['steps'], v['loads'], v['miss'], v['stores'], v['est_ms_lo'], v['est_ms_hi']))
print(' cyc%   insns  loads  miss stores entries  function')
for x in res[:28]: print('%5.1f %7d %6d %5d %6d %7d  %s' % (100.0 * x['cycles_lo'] / ct, x['insns'] // nfr, x['loads'] // nfr, x['dmiss'] // nfr, x['stores'] // nfr, x['entries'] // nfr, x['name']))
