#!/usr/bin/env python3
"""Analyze a host call trace of Doom against an i960 register-cache model.
usage: analyze.py doom-trace calls.bin ASM_DIR FRAMES OUT.json
Events: 32-bit words, function address with bit 31 set for enter and clear for exit.
Model: the processor keeps up to N caller frames in its register cache. A `call` when N are
cached spills the oldest (16 words to the stack); a `ret` whose caller frame is not cached
fills it (16 words from the stack). Leaf procedures entered with `bal` do not touch the cache."""
import sys, subprocess, json, re, array, collections, glob
exe, trace, asmdir, frames, out = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
names = {}
for l in subprocess.check_output(['nm', exe], text=True).splitlines():
    p = l.split()
    if len(p) == 3 and p[1] in 'tT': names[int(p[0], 16)] = p[2]
leaf = set()
for f in glob.glob(asmdir + '/*.s'):
    for m in re.finditer(r'\.leafproc\s+_(\w+),', open(f).read()): leaf.add(m.group(1))
ev = array.array('I'); ev.frombytes(open(trace, 'rb').read())
calls = collections.Counter(); depth = 0; maxd = 0; dh = collections.Counter()
NS = (4, 6, 8, 12, 16)
st = {(n, m): dict(cached=0, spill=0, fill=0) for n in NS for m in ('call', 'bal')}
stack = []
for e in ev:
    a = e & 0x7fffffff; nm = names.get(a, hex(a))
    if e & 0x80000000:
        calls[nm] += 1; depth += 1; maxd = max(maxd, depth); dh[depth] += 1; stack.append(nm)
        for (n, m), s in st.items():
            if m == 'bal' and nm in leaf: continue
            if s['cached'] == n: s['spill'] += 1
            else: s['cached'] += 1
    else:
        depth -= 1
        if stack: stack.pop()
        for (n, m), s in st.items():
            if m == 'bal' and nm in leaf: continue
            if s['cached'] == 0: s['fill'] += 1
            else: s['cached'] -= 1
tot = sum(calls.values()); lc = sum(c for n, c in calls.items() if n in leaf)
res = dict(frames=frames, calls_per_frame=tot / frames, leaf_calls_per_frame=lc / frames, leaf_share=lc / tot,
           max_depth_in_window=maxd, leafprocs_in_asm=len(leaf),
           depth_histogram={k: v for k, v in sorted(dh.items())},
           model={'N=%d,%s' % k: dict(spills_per_frame=v['spill'] / frames, fills_per_frame=v['fill'] / frames) for k, v in st.items()},
           top=[dict(name=n, calls_per_frame=c / frames, leafproc=n in leaf) for n, c in calls.most_common(40)])
json.dump(res, open(out, 'w'), indent=1)
print(json.dumps({k: res[k] for k in ('calls_per_frame', 'leaf_calls_per_frame', 'leaf_share', 'max_depth_in_window')}))
for k, v in res['model'].items(): print(k, v)
for t in res['top'][:25]: print('%9.1f %s %s' % (t['calls_per_frame'], 'LEAF' if t['leafproc'] else '    ', t['name']))
