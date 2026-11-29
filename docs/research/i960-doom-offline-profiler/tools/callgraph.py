#!/usr/bin/env python3
"""Static call graph of a relocatable i960 ELF from `objdump -dr` output.
usage: callgraph.py ENGINE.dis [target ...]   -> callers of each target; with no targets, a summary JSON."""
import re, sys, collections, json
def parse(path):
    cur = None; calls = collections.defaultdict(collections.Counter); leaf = set(); hist = []; insns = collections.Counter()
    for l in open(path):
        m = re.match(r'^([0-9a-f]+) <(\S+)>:', l)
        if m:
            n = m.group(2)
            if n.endswith('.lf'): leaf.add('_' + n[:-3])
            elif not n.startswith(('L', '.')): cur = n
            continue
        if re.match(r'\s+[0-9a-f]+:\s+([0-9a-f]{2} ){4}', l):
            hist = (hist + [l])[-2:]
            p = l.split('\t')
            if len(p) > 2 and cur: insns[cur] += 1
            continue
        m = re.search(r'R_960_32\s+(_\w+)', l)
        if m and cur and hist and any(k in hist[0] for k in ('callx', '\tbx', 'balx')):
            calls[cur][m.group(1)] += 1
    return calls, leaf, insns
if __name__ == '__main__':
    calls, leaf, insns = parse(sys.argv[1])
    if len(sys.argv) == 2:
        tot = sum(sum(c.values()) for c in calls.values()); tl = sum(v for c in calls.values() for t, v in c.items() if t in leaf)
        print(json.dumps(dict(functions=len(insns), leafprocs=len(leaf), direct_call_sites=tot, sites_calling_leafprocs=tl)))
    for t in sys.argv[2:]:
        cs = sorted(((c, n[t]) for c, n in calls.items() if t in n), key=lambda z: -z[1])
        print(t, '(leafproc)' if t in leaf else '', sum(x for _, x in cs), 'sites:', ' '.join('%s(%d)' % z for z in cs[:16]))
