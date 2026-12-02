#!/usr/bin/env python3
"""Run the card's native-firmware Doom II session against the AcceleRAID 160 emulator.

usage: play_native.py [--wad DOOM2.WAD] [--port 8088]     then open http://127.0.0.1:8088/

The whole chain is the card's: the 1 MiB native RTEMS flash image that is on the Slot 5 card
boots from reset in rtems/accele160/emulator, and the unmodified host program
host/accele160/doom_native/run_browser.py then does what it does on the Linux PC: RAM1 upload
of the RC1 runner page, SEAL (SHA-256 on the i960), RUN, WAD1 reads, ENG1 frames and keys.

Not emulated: PCI. BAR0 and PIATVR are replaced by direct access to the same controller RAM
through the emulator's bridge socket, and the i960 only advances while the host program
sleeps (QUANTUM instructions per millisecond of sleep). No cache, bus or SDRAM timing, so the
frame rate says nothing about the card. No card and no PC is touched.
"""
import argparse, array, builtins, hashlib, os, socket, subprocess, sys, tempfile, time, types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'host/accele160/doom_native'))
import run_browser, run_ram_payload                                    # noqa: E402
from run_ram_payload import Ram1, CONTROL, DEFAULT, MAGIC, VERSION     # noqa: E402

RELEASE = ROOT / 'artifacts/current/accele160-doom-v43-rc1'
FIRMWARE = ROOT / 'artifacts/current/accele160-writer-gate-corrected-offline-20261122/candidate.bin'
FIRMWARE_SHA256 = 'b35b1e8312336532fae9175fdc3d0d0be7b80b14281434f42af1db294662c695'   # flashed 2026-11-23
EMULATOR = ROOT / 'rtems/accele160/emulator/build/accele160-emu'
QUANTUM = 20000   # i960 instructions per millisecond the host program sleeps; a polling grain, not a speed

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('--wad', type=Path, default=Path.home() / 'dosbox/doom2/DOOM2.WAD', help='the pinned Doom II WAD (hash checked)')
p.add_argument('--port', type=int, default=8088)
p.add_argument('--stop-after-frames', type=int, default=0, help='benchmark mode of run_browser.py (200..10000)')
a = p.parse_args()
assert hashlib.sha256(FIRMWARE.read_bytes()).hexdigest() == FIRMWARE_SHA256
if not EMULATOR.exists():
    sys.exit('build the emulator first: sh %s' % (EMULATOR.parent.parent / 'build.sh'))
work = Path(tempfile.mkdtemp(prefix='accele160-emu-'))


class Bar:
    """BAR0 as run_ram_payload uses it: bytes 4096..8191 are controller RAM at PIATVR + 0x1000."""
    def __init__(self, link): self.link = link

    def __getitem__(self, s):
        assert 4096 <= s.start <= s.stop <= 8192 and s.start % 4 == 0
        words = array.array('I', bytes.fromhex(self.link.cmd('X %08x %d' % (
            self.link.mapping + s.start, (s.stop - s.start + 3) & ~3)).decode()))
        words.byteswap()                      # the reply is %08x per word
        return words.tobytes()[:s.stop - s.start]

    def __setitem__(self, s, data):
        assert 4096 <= s.start <= 8192 - len(data) and s.start % 64 == 0
        address, pos = self.link.mapping + s.start, 0
        for size, form in ((64, 'B %08x %s'), (4, 'W %08x 4 %s'), (1, 'W %08x 1 %s')):
            while len(data) - pos >= size:
                chunk = data[pos:pos + size]
                self.link.cmd(form % (address + pos, chunk.hex() if size == 64 else '%x' % int.from_bytes(chunk, 'little')))
                pos += size


class EmuRam1(Ram1):
    def __enter__(self):
        sock = work / 'bridge.sock'
        self.emu = subprocess.Popen([str(EMULATOR), str(FIRMWARE), '4000000', '--board-id=11', '--quiet-trace',
                                     '--model-config-retry', '--bridge-socket=%s' % sock],   # as test_native_ram_loader_gate.py
                                    stdout=(work / 'emulator.log').open('w'), stderr=subprocess.STDOUT)
        while not sock.exists():
            if self.emu.poll() is not None: raise RuntimeError('emulator exited, see %s' % (work / 'emulator.log'))
            time.sleep(0.05)
        self.conn = socket.socket(socket.AF_UNIX); self.conn.connect(str(sock))
        self.reply = self.conn.makefile('rb')
        if self.cmd('R c0001f1c 4 0') != b'50415353': raise RuntimeError('native RTEMS did not report PASS')
        self.mapping, self.bar = DEFAULT, Bar(self)
        self.map_page(CONTROL)
        if self.word(0) != MAGIC or self.word(10) != VERSION: raise RuntimeError('RAM1 service absent')
        if self.word(1) != self.word(2) or self.word(8) != 0 or self.word(9) != 0: raise RuntimeError('RAM1 session is not idle')
        self.sequence = self.word(2)
        print('native RTEMS firmware booted in the emulator, RAM1 service idle', flush=True)
        return self

    def __exit__(self, *exc): self.emu.kill()

    def cmd(self, line):
        self.conn.sendall(line.encode() + b'\n')
        reply = self.reply.readline().strip()
        if not reply or reply == b'ERR': raise RuntimeError('emulator refused %r (CPU fault if it was T)' % line[:40])
        return reply

    def map_page(self, value): self.mapping = value
    def word(self, index): return int(self.cmd('R %08x 4 0' % (self.mapping + 4096 + 4 * index)), 16)
    def write_word(self, index, value): self.cmd('W %08x 4 %08x' % (self.mapping + 4096 + 4 * index, value))


link = []
steps = [0, time.monotonic()]
def sleep(seconds):                           # the only place the emulated i960 runs
    n = max(1, round(seconds * 1000)) * QUANTUM
    link[0].cmd('T %d' % n); steps[0] += n
class Linked(EmuRam1):
    def __enter__(self): link.append(self); return super().__enter__()

page = (ROOT / 'rtems/accele160/doom_dma/index.html').read_bytes()
for old, new in ((b'Doom on AcceleRAID 160</h1>', b'Doom II on the emulated AcceleRAID 160</h1>'), (b'Doom on AcceleRAID 160</title>', b'Doom II on the emulated AcceleRAID 160</title>'),
                 (b'under RTEMS on the i960 card.', b'on the native RTEMS firmware in the AcceleRAID 160 emulator on this computer. No card is involved.'),
                 (b'setInterval(refresh,50)', b'setInterval(refresh,16)')):
    assert old in page
    page = page.replace(old, new)
(work / 'index.html').write_bytes(page)
(work / 'boot_id').write_text('emulator\n')

fake_time = types.SimpleNamespace(monotonic=time.monotonic, sleep=sleep)
run_browser.time = run_ram_payload.time = fake_time
run_browser.Ram1 = Linked
run_browser.select = lambda target, profile: {'driver': None, 'emulated': True}
run_browser.require_unbound_or_absent = lambda peer, profile: {'present': False}
run_browser.DEVICE = work / 'no-such-device'
run_browser.open = lambda path, mode: builtins.open(work / 'lock', mode)          # /run/lock on the PC
run_browser.Path = lambda path: work / 'boot_id' if str(path).startswith('/proc/') else Path(path)
sys.argv = [sys.argv[0], '--image', str(RELEASE / 'ram1/runner-page.bin'), '--manifest', str(RELEASE / 'ram1/runner-manifest.json'),
            '--html', str(work / 'index.html'), '--cache-upper', '--engine-cached', '--wad', str(a.wad), '--out', str(work / 'receipt'),
            '--listen-host', '127.0.0.1', '--port', str(a.port)] + (['--stop-after-frames', str(a.stop_after_frames)] if a.stop_after_frames else [])
print('open http://127.0.0.1:%d/   (log and receipt in %s)' % (a.port, work), flush=True)
try:
    run_browser.main()
finally:
    print('%.0f million i960 instructions in %.0f s' % (steps[0] / 1e6, time.monotonic() - steps[1]))
