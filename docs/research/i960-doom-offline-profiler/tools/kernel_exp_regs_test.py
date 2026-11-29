#!/usr/bin/env pypy3
"""Run the kernel's compiled experiment routines (from a kernel build's app.o) against
modelled registers and check the exact sequence of register writes and data-cache
invalidations. This exercises the i960 code the compiler produced, not the C source.

usage: kernel_exp_regs_test.py KERNEL_BUILD_DIR RTEMS_BUILD_DIR TOOLCHAIN_PREFIX
KERNEL_BUILD_DIR is the output of rtems/accele160/doom_dma/build.sh built with all three
DOOM_EXP_* switches; RTEMS_BUILD_DIR is the tree it was linked against. The kernel's
objects are relinked at 0x100000 because the interpreter has a flat low memory."""
import sys, os, struct, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from i960fast import CPU, Trap, Stop
build, rtems, tc = sys.argv[1], sys.argv[2], sys.argv[3]; ld, nm = tc + '/bin/i960-elf-ld', tc + '/bin/i960-elf-nm'
work = tempfile.mkdtemp(); elf = work + '/app.elf'
subprocess.run([ld, '-Ttext=0x100000', '-e', '_start', '--defsym', '__bss_start=0', '--defsym', '__bss_end=0'] + [build + '/' + o for o in ('start.o', 'app.o', 'exp_stack.o', 'terminal.o', 'timer_isr.o', 'cache.o', 'arena.o', 'sha256.o')] + [rtems + '/context.o', rtems + '/libc.o', rtems + '/librtems-bounded.a', '-o', elf], check=True)
d = open(elf, 'rb').read(); phoff, = struct.unpack_from('<I', d, 28); phentsize, phnum = struct.unpack_from('<HH', d, 42)
sym = {l.split()[2]: int(l.split()[0], 16) for l in subprocess.check_output([nm, elf], universal_newlines=True).splitlines() if len(l.split()) == 3}
LMADR0, LMMR0, BIUCR, FATAL = 0xff008108, 0xff00810c, 0x1640, 0xfff00000
def machine(regs, stuck=()):
    c = CPU(4 << 20, 0x100000, 0x80000); log = []
    for i in range(phnum):
        t, off, va, pa, fsz, msz = struct.unpack_from('<6I', d, phoff + i * phentsize)
        if t == 1 and fsz: c.mem[va:va + fsz] = d[off:off + fsz]
    # bounded_fatal: replace its entry with `st g0,0xfff00000` so the code is reported and the run stops
    f = sym['_bounded_fatal']; c.mem[f:f + 8] = struct.pack('<II', 0x92803000, FATAL)
    c.wr32(BIUCR, regs.get(BIUCR, 0))
    def rd(a): return regs.get(a, 0)
    def wr(a, v):
        if a == FATAL: log.append(('fatal', v)); raise Stop()
        log.append((a, v))
        if a not in stuck: regs[a] = v
    c.mmio = rd; c.mmio_write = wr; c.r[1] = 0x300000; c.r[31] = 0x300000 - 64
    return c, log
def call(c, name):
    # dcctl is a no-op in the interpreter; count invalidations by counting its executions
    try: c.run(sym[name], 100000)
    except Stop: pass
fails = 0
def check(name, cond):
    global fails; print('%-58s %s' % (name, 'ok' if cond else 'FAIL')); fails += not cond
stock = {LMADR0: 0xc0000002, LMMR0: 0xffc00001}
regs = dict(stock); c, log = machine(regs); call(c, '_exp_kernel_cache_enter')
check('kernel cache enter: writes disable, address, mask in order', log == [(LMMR0, 0xffc00000), (LMADR0, 0xc0700002), (LMMR0, 0xfff80001)])
c2, log2 = machine(regs); call(c2, '_exp_kernel_cache_leave')
check('kernel cache leave: restores the stock template', log2 == [(LMMR0, 0xfff80000), (LMADR0, 0xc0000002), (LMMR0, 0xffc00001)] and regs == stock)
for bad, code, fn in [({LMADR0: 0xc0400002, LMMR0: 0xffc00001}, 0x77e20, '_exp_kernel_cache_enter'), ({LMADR0: 0xc0000002, LMMR0: 0xffe00001}, 0x77e20, '_exp_kernel_cache_enter'),
                      ({LMADR0: 0xc0800002, LMMR0: 0xfff80001}, 0x77e22, '_exp_kernel_cache_leave')]:
    c, log = machine(dict(bad)); call(c, fn); check('%s refuses %08x/%08x with %x before any write' % (fn[5:], bad[LMADR0], bad[LMMR0], code), log == [('fatal', code)])
c, log = machine(dict(stock), stuck=(LMADR0,)); call(c, '_exp_kernel_cache_enter'); check('kernel cache enter: readback mismatch is fatal 77e21', log[-1] == ('fatal', 0x77e21))
# Count dcctl executions in the two routines (two invalidations each)
def dcctl_count(name, end):
    n = 0
    for a in range(sym[name], sym[end], 4):
        w, = struct.unpack_from('<I', c.mem, a)
        if (w >> 24) == 0x65 and ((w >> 7) & 0xf) == 0xc: n += 1
    return n
check('two dcctl invalidations in enter and in leave', dcctl_count('_exp_kernel_cache_enter', '_exp_kernel_cache_leave') == 2 and dcctl_count('_exp_kernel_cache_leave', '_exp_biu_enter') == 2)
for start, during in [(2, 3), (3, 3), (0, 1)]:
    c, log = machine({BIUCR: start}); call(c, '_exp_biu_enter'); mid = c.rd32(BIUCR); call(c, '_exp_biu_leave')
    check('prefetch: BIUCR %d -> %d while running -> %d' % (start, during, start), mid == during and c.rd32(BIUCR) == start and not log)
c, log = machine({BIUCR: 6}); call(c, '_exp_biu_enter'); check('prefetch: reserved bits set is fatal 77e30, register untouched', log == [('fatal', 0x77e30)] and c.rd32(BIUCR) == 6)
c, log = machine({BIUCR: 2}); call(c, '_exp_biu_enter'); c.wr32(BIUCR, 2); call(c, '_exp_biu_leave'); check('prefetch: register changed underneath is fatal 77e32', log == [('fatal', 0x77e32)])
print('ALL REGISTER TESTS PASSED' if not fails else '%d FAILURES' % fails); sys.exit(1 if fails else 0)
