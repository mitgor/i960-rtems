#!/usr/bin/env python3
"""Decode calib2 frame trailers and derive cycles per operation.

usage: calib2_decode.py COUNTS.json FRAME_OR_TRAILER... [--mhz 100] [--predict]

Each input is a frame file (trailer at offset 65024), a bare 512-byte trailer, or the JSON
written by doomrun.py --trailers. With
--predict no inputs are needed: the current cost model's expected times are printed
instead, for comparison with a later card run."""
import json, struct, sys, statistics
args = [a for a in sys.argv[1:] if not a.startswith('--')]; mhz = 100.0
if '--mhz' in sys.argv: mhz = float(sys.argv[sys.argv.index('--mhz') + 1]); args.remove(sys.argv[sys.argv.index('--mhz') + 1])
counts = {r['case']: r for r in json.load(open(args[0]))}
NAMES = ['baseline: 1 register op', '4 register ops', 'load (reg)', 'load off(reg)', 'load scaled index, 1 KiB', 'load, address in registers', 'byte load',
         'word store', 'byte store', '16-bit store', 'byte store, 320 stride', 'two byte stores, 320 stride', '16-bit store, 320 stride', 'on-chip RAM load',
         'call + ret', 'branch-and-return via register', 'mulo', 'emul', 'divo', 'alternating branch', 'word loads over 64 KiB', 'ldq over 64 KiB',
         'word stores over 64 KiB', 'stq over 64 KiB', 'stl over 64 KiB', 'byte stores over 64 KiB',
         'ldq + 3 word loads of the same line', '4 word loads of one line', 'ldl + load of its second word', 'ldq/stq copy', 'word copy',
         'two word loads 64 KiB apart', 'two word stores 64 KiB apart', 'word loads, new SDRAM row each']
cyc = {}
if '--predict' in sys.argv:
    for k, r in counts.items():
        it = r['insns'] / 1048576.0; ld = r['loads'] / 1048576.0; st = r['stores'] / 1048576.0; miss = r['read_miss_words'] / 1048576.0
        cyc[k] = (it - ld - st) * 1.25 + (ld - miss) * 8 + miss * 35 + st * 7
    print('model prediction (1.25 / 8 / 35 / 7 cycles); cycles per iteration and ms per 1,048,576 iterations at %g MHz' % mhz)
else:
    ms = {}; cfg = None
    recs = []
    for f in args[1:]:
        if f.endswith('.json'): recs += [(f, tuple(x)) for x in json.load(open(f))]   # doomrun.py --trailers output
        else:
            d = open(f, 'rb').read(); t = d[65024:65536] if len(d) >= 65536 else d[:512]
            recs.append((f, struct.unpack_from('<24I', t)))
    for f, r in recs:
        if r[0] != 0x31423243: continue
        assert r[1] == 1 and r[3] == (r[2] - 1) % r[11], 'bad record in ' + f
        assert r[7] == r[8], 'cache status changed in ' + f
        if r[3] != 13 and counts[r[3]]['result'] != r[6] and r[4] == 1048576: raise SystemExit('result mismatch in %s case %d' % (f, r[3]))
        ms.setdefault(r[3], []).append(r[5] * 1048576.0 / r[4])
        if r[18] == 2: cfg = r[17], r[19], r[20], r[21], r[22]
    for k, v in ms.items(): cyc[k] = statistics.median(v) * 1e-3 * mhz * 1e6 / 1048576.0
    if cfg:
        e, sd, b0, b1, bi = cfg
        print('memory controller: ECCR=%#x (ECC %s, 1-bit correct %s, multi-bit report %s, 1-bit report %s)  SDCR=%#x (%d-bit data bus)' % (e, 'on' if e & 8 else 'off', 'on' if e & 4 else 'off', 'on' if e & 2 else 'off', 'on' if e & 1 else 'off', sd, 64 if sd & 4 else 32))
        print('  SBR0=%#x SBR1=%#x (%s Mbit parts, bank 0 ends at %d MiB, bank 1 at %d MiB)  BIUCR=%#x (write merging %s, instruction prefetch %s)' % (b0, b1, 64 if b0 >> 31 else 16, (b0 & 63) * 4, (b1 & 63) * 4, bi, 'on' if bi & 2 else 'off', 'on' if bi & 1 else 'off'))
    print('measured; cycles per iteration at %g MHz (median of %s samples per case)' % (mhz, sorted({len(v) for v in ms.values()})))
for k in sorted(cyc): print('%2d %-34s %7.2f cycles  %7.1f ms' % (k, NAMES[k], cyc[k], cyc[k] * 1048576 / (mhz * 1e3)))
def d(a, b): return cyc[a] - cyc[b] if a in cyc and b in cyc else float('nan')
plain = d(1, 0) / 3
print('\nderived (cycles):')
for name, v in [('plain register instruction', plain), ('loop overhead (increment and taken branch)', cyc.get(0, float('nan')) - plain),
                ('cached load, register indirect', d(2, 0)), ('cached load, offset(reg)', d(3, 0)), ('cached load, scaled index', d(4, 0) - plain),
                ('cached byte load', d(6, 0)), ('on-chip RAM load, scaled index', d(13, 0) - plain),
                ('word store, same word', d(7, 0) + plain), ('byte store, same byte', d(8, 0) + plain), ('16-bit store', d(9, 0) + plain),
                ('byte store at 320 stride', d(10, 0) - plain), ('second adjacent byte store', d(11, 10)), ('16-bit store at 320 stride', d(12, 0) - plain),
                ('uncached word load', d(20, 0) - 2 * plain), ('ldq, per word', (d(21, 0) - 2 * plain) / 4),
                ('sequential word store', d(22, 0) - plain), ('stq, per word', (d(23, 0) - plain) / 4), ('stl, per word', (d(24, 0) - plain) / 2), ('sequential byte store', d(25, 0) - plain),
                ('word load after ldq of its line (cached if about 8)', d(26, 21) / 3 - plain), ('word load after ld of another word of the line', d(27, 20) / 3 - plain),
                ('second word after ldl (cached if about 8)', d(28, 20) - plain), ('ldq/stq copy, per word', (d(29, 0) - 3 * plain) / 4), ('word copy, per word', d(30, 0) - 3 * plain),
                ('SDRAM row change, per load (two streams)', (cyc.get(31, float('nan')) - 2 * cyc.get(20, float('nan')) + cyc.get(0, float('nan')) + plain) / 2), ('SDRAM row change, per store (two streams)', (cyc.get(32, float('nan')) - 2 * cyc.get(22, float('nan')) + cyc.get(0, float('nan'))) / 2), ('SDRAM row change, per load (stride)', d(33, 20)),
                ('call + ret', d(14, 0) + plain), ('lda + b + bx', d(15, 0) + plain), ('mulo', d(16, 0)), ('emul', d(17, 0)), ('divo', d(18, 0) - plain)]:
    print('  %-44s %7.2f' % (name, v))
