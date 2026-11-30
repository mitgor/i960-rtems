#!/usr/bin/env pypy3
"""Play the published Accele160-Doom-v43-RC1 engine in the offline i960 interpreter.

usage: play.py [--port 8087] [--wad freedoom1.wad] [--uncapped]     then open http://127.0.0.1:8087/
       play.py --check     replay the published 168-frame walk and compare every frame

Real i960 code: the RC1 engine template from artifacts/current/accele160-doom-v43-rc1 is
relocated the way the card loader does it and entered at its entry point with the project's
runtime API, as tools/doomrun.py does. Host hooks stand in for the RTEMS kernel, the WAD
transport and the frame transport; no kernel, DMA, PCI or cache timing is emulated, so the
frame rate here says nothing about the card. The page and key protocol are the card's
(rtems/accele160/doom_dma). Needs pypy3 (CPython is about 50 times slower). No card is touched.
"""
import argparse, hashlib, http.server, json, struct, sys, time, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'docs/research/i960-doom-offline-profiler/tools'), str(ROOT / 'rtems/accele160/doom_dma')]
import browser
from i960fast import CPU, Trap, Stop, M32

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('--port', type=int, default=8087)
p.add_argument('--wad', help='default: freedoom1.wad from the pinned artifacts/doom-m1-20261011/freedoom-0.13.0.zip')
p.add_argument('--engine', type=Path, default=ROOT / 'artifacts/current/accele160-doom-v43-rc1/rtems/engine',
               help='directory with manifest.json and template.bin from runtime/engine/admit.py')
p.add_argument('--uncapped', action='store_true', help='virtual clock as in doomrun.py: one game tic per frame, as fast as the interpreter goes')
p.add_argument('--check', action='store_true', help='replay tools/keys.txt on the virtual clock, compare all 168 frames with the published RC1 hashes, exit')
a = p.parse_args()
if a.check:
    a.uncapped = True; a.port = 0
    want = json.loads((ROOT / 'artifacts/current/accele160-doom-v43-rc1/evidence/replay.json').read_text())['rtems']['pixel_hashes']
    script = {}
    for item in (ROOT / 'docs/research/i960-doom-offline-profiler/tools/keys.txt').read_text().strip().split(','):
        f, k = item.split(':'); script.setdefault(int(f), []).append((k[0] == '+') << 8 | int(k[1:]))

# Same guest layout as doomrun.py.
TEXT = 0x100000; MEM = 48 << 20; HEAP = 0x1000000; STACK = 0x0f00000; API = 0x8000
man = json.loads((a.engine / 'manifest.json').read_text())
image = bytearray((a.engine / 'template.bin').read_bytes())
assert hashlib.sha256(image).hexdigest() == man['template_sha256'] and man['link_base'] == 0 and man['startup']['play']
for site in man['relocations']:
    struct.pack_into('<I', image, site, struct.unpack_from('<I', image, site)[0] + TEXT)
if a.wad:
    wad = Path(a.wad).read_bytes()
else:
    z = zipfile.ZipFile(ROOT / 'artifacts/doom-m1-20261011/freedoom-0.13.0.zip')
    wad = z.read(next(n for n in z.namelist() if n.endswith('/freedoom1.wad')))
    assert hashlib.sha256(wad).hexdigest() == '7323bcc168c5a45ff10749b339960e98314740a734c30d4b9f3337001f9e703d'

# The card's browser module binds every interface; this is a local toy, keep it on loopback.
browser.ThreadingHTTPServer = lambda addr, handler: http.server.ThreadingHTTPServer(('127.0.0.1', addr[1]), handler)
session = browser.BrowserSession(port=a.port)
for old, new in ((b'Doom on AcceleRAID 160</h1>', b'Doom in the i960 interpreter</h1>'), (b'Doom on AcceleRAID 160</title>', b'Doom in the i960 interpreter</title>'),
                 (b'Startup can take a few minutes.', b'Startup takes a few seconds.'), (b' while RTEMS keeps ownership', b''),
                 (b'under RTEMS on the i960 card.', b'as real i960 code (the v43 RC1 engine) in an interpreter on this computer. No card is involved.'),
                 (b'setInterval(refresh,50)', b'setInterval(refresh,12)')):   # the card page polls at 20 Hz; the engine can do 35
    assert old in session.page
    session.page = session.page.replace(old, new)
print('open http://127.0.0.1:%d/' % session.port, flush=True)
generation = 0

def game(run_id):
    global generation
    cpu = CPU(MEM, TEXT, man['sections'][0]['memory_bytes'] + 16)
    cpu.mem[TEXT:TEXT + len(image)] = image
    st = dict(heap=HEAP, ms=1000, frames=0, t=time.monotonic(), n=0, steps=0)
    t0 = time.monotonic()
    def ret(c, v): c.r[16] = v & M32
    def h_alloc(c):
        ptr = st['heap']; st['heap'] = (ptr + c.r[16] + 63) & ~63
        if st['heap'] > MEM - 65536: raise Trap('guest heap exhausted')
        ret(c, ptr)
    def h_ticks(c): ret(c, st['ms'] if a.uncapped else 1000 + int((time.monotonic() - t0) * 1000))
    def h_read(c):
        off, buf = c.r[17], c.r[18]; chunk = wad[off:off + c.r[19]]
        c.mem[buf:buf + len(chunk)] = chunk; ret(c, len(chunk))
    def h_wait(c):
        if a.uncapped: st['ms'] += c.r[16]
        else: time.sleep(c.r[16] / 1000)
        ret(c, 0)
    def h_mark(c):
        global generation
        if c.r[16] == 101:                           # DG_GetKey: 1 = none, else 2 + (down << 8 | key)
            event = session.next_key()
            return ret(c, 1 if event is None else 2 + event)
        if c.r[16] == 100:                           # DG_DrawFrame: g1 = 64000 pixels, palette, trailer
            if session.stop.is_set(): raise Stop()
            generation += 1; st['frames'] += 1; frame = c.r[17]
            if a.check:
                got = hashlib.sha256(bytes(c.mem[frame:frame + 64000])).hexdigest()[:16]
                assert got == want[st['frames'] - 1], 'frame %d is %s, published %s' % (st['frames'], got, want[st['frames'] - 1])
                session.events.extend(script.get(st['frames'], []))
                if st['frames'] == len(want): raise Stop()
            session.publish(generation, bytes(c.mem[frame:frame + 65536]))
            now = time.monotonic()
            if now - st['t'] >= 1:
                fps = (st['frames'] - st['n']) / (now - st['t']); mips = (c.steps - st['steps']) / (now - st['t']) / 1e6
                st.update(t=now, n=st['frames'], steps=c.steps, fps=fps)
                print('game %d frame %d: %.1f frames/s, %.1f million i960 instructions/s' % (run_id, st['frames'], fps, mips), flush=True)
            session.message = 'i960 interpreter, RC1 engine · frame %d · %.1f frames/s' % (st['frames'], st.get('fps', 0))
        ret(c, 1)
    hooks = [h_alloc, lambda c: None, h_ticks, h_read, lambda c: ret(c, 1), h_wait, lambda c: ret(c, 0), h_mark]
    for i, fn in enumerate(hooks): cpu.hooks[MEM + 16 * i] = fn
    H = lambda i: MEM + 16 * i
    words = ([0x31545244, 0x00010001, 96, 15, 4, 1, 8 << 20, 65536, 1, len(wad)] + [0] * 8 + [H(0), H(1), H(2), H(3), 0, 0]   # io
             + [0x3252444f, 0x00020001, 144, 15, H(4), H(5), H(6), 0]                                                    # owned
             + [H(7), 0, 0, 0])                                                                                          # checkpoint
    for i, v in enumerate(words): cpu.wr32(API + 4 * i, v)
    cpu.mmio = lambda addr: 0
    cpu.r[16] = API; cpu.r[1] = STACK; cpu.r[31] = STACK - 64
    try:
        cpu.run(TEXT + man['entry'], 1 << 62)
        return 'engine returned %08x' % cpu.r[16]
    except Stop: return 'stopped'
    except Trap as e: return 'trap: %s at %08x' % (e, cpu.ip)
    except IndexError: return 'engine left its code at %08x; menu Quit does this, the interpreter has no longjmp' % cpu.ip

run_id = 1
try:
    while True:
        session.begin_game(run_id)
        session.message = 'Loading Doom in the interpreter (about five seconds)…'
        why = game(run_id)
        print('game %d ended: %s' % (run_id, why), flush=True)
        if a.check:
            if why != 'stopped': sys.exit(1)
            print('check passed: %d frames equal the published RC1 hashes' % len(want)); sys.exit(0)
        session.idle(run_id)
        session.message = 'Game %d ended (%s). Click Start new game.' % (run_id, why)
        session.restart.wait(); run_id += 1
except KeyboardInterrupt:
    pass
