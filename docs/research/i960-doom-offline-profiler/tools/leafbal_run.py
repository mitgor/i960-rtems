import sys, struct, subprocess
sys.path.insert(0, sys.argv[1]); from i960fast import CPU
d = open('lb.elf','rb').read(); phoff, = struct.unpack_from('<I', d, 28); phentsize, phnum = struct.unpack_from('<HH', d, 42)
sym = {l.split()[2]: int(l.split()[0], 16) for l in subprocess.check_output([sys.argv[2], 'lb.elf'], universal_newlines=True).splitlines() if len(l.split()) == 3}
c = CPU(4 << 20, 0x100000, 0x1000)
for i in range(phnum):
    t, off, va, pa, fsz, msz = struct.unpack_from('<6I', d, phoff + i * phentsize)
    if t == 1 and fsz: c.mem[va:va + fsz] = d[off:off + fsz]
c.r[1] = 0x300000; c.r[31] = 0x300000 - 64
c.run(sym['_outer'], 1000)
print('result g0 =', c.r[16], '(correct would be 3*5+3 = 18, +1 in the caller, +100 in the outer caller = 119)')
