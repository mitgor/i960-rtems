#!/usr/bin/env python3
"""Find i960 code that consumes a condition code last written by a compare-and-branch or bbs/bbc.

GCC's i960.md (all GNU releases through 3.4.6) does not tell the optimizers that
cmpib*/cmpob*/bbs/bbc overwrite AC.cc, so GCC can leave an earlier cmpi/cmpo before such a
branch and consume "its" result after it.  GCC never emits that sequence on purpose, so every
hit in compiler output is a real miscompile on the path reported.  Hand-written assembly may
use the idiom deliberately; review those hits.

usage: cc_hazard_scan.py OBJDUMP file [file...]   (prints JSON)
"""
import json, re, subprocess, sys
CC = '(?:e|ne|l|le|g|ge|o|no)'
RE_CLOB = re.compile(r'^(?:cmp[io]b%s|bbs|bbc)(?:\.[tf])?$' % CC)
RE_USE = re.compile(r'^(?:test%s|b%s|fault%s|sel%s|add[io]%s|sub[io]%s|addc|subc|concmp[io])(?:\.[tf])?$' % ((CC,) * 6))
WRITE = {'cmpi', 'cmpo', 'cmpib', 'cmpob', 'cmpis', 'cmpos', 'concmpi', 'concmpo', 'cmpinci', 'cmpinco',
         'cmpdeci', 'cmpdeco', 'chkbit', 'scanbyte', 'scanbit', 'spanbit', 'cmpr', 'cmprl', 'addc', 'subc', 'modac',
         'cmpstr', 'atmod'}
CALLS = {'call', 'callx', 'calls', 'bal', 'balx', 'callj'}
UNCOND = {'b', 'bx', 'ret', 'b.t', 'b.f'}
RE_BCC = re.compile(r'^b%s(?:\.[tf])?$' % CC)

def likely_data(h):
    """Constant tables and strings live in .text on this target and decode as nonsense."""
    t = h['consumer'] + ' ' + h['clobber']
    return bool(h['function'].startswith('LC') or re.search(r'\bsf\d|\.[tf]\b|\(bad\)', t)
                or re.search(r': (?:test\w+|sel\w+) \d', h['consumer']))

def functions(objdump, path):
    nm = objdump.replace('objdump', 'nm')
    try:
        out = subprocess.check_output([nm, '-n', path], text=True, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        return []
    return [(int(a, 16), n) for a, t, n in (l.split() for l in out.splitlines() if len(l.split()) == 3)
            if t in 'Tt' and not re.match(r'^(L\d|LC\d|Li960|gcc2_|___gnu)', n)]

def scan(objdump, path):
    try:
        args = ['-D', '-b', 'binary', '-m', 'i960'] if path.endswith('.bin') else ['-d']   # raw images: whole file as code
        text = subprocess.check_output([objdump, *args, '--no-show-raw-insn', path], text=True, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        return None
    ins = []; sym = '?'
    for line in text.splitlines():
        m = re.match(r'^([0-9a-f]+) <(.+)>:$', line)
        if m:
            sym = m.group(2); continue
        m = re.match(r'^\s*([0-9a-f]+):\s+(\S+)\s*(.*)$', line)
        if not m or m.group(2).startswith('.') or m.group(2) == '(bad)':
            continue
        a = int(m.group(1), 16); mn = m.group(2); ops = m.group(3)
        t = re.search(r'(?:^|,|\s)(?:0x)?([0-9a-f]+) <', ops)
        ins.append(dict(a=a, mn=mn, ops=ops, sym=sym, tgt=int(t.group(1), 16) if t else None))
    idx = {i['a']: k for k, i in enumerate(ins)}
    into = {}
    for k, i in enumerate(ins):
        base = i['mn'].split('.')[0]
        if i['tgt'] is not None and (base == 'b' or RE_BCC.match(i['mn']) or RE_CLOB.match(i['mn'])):
            if i['tgt'] in idx:
                into.setdefault(idx[i['tgt']], []).append(k)
    hits = []
    for k, i in enumerate(ins):
        if not RE_USE.match(i['mn']):
            continue
        seen = set(); todo = [(k, 0)]; found = None
        while todo and not found:
            cur, depth = todo.pop()
            if depth > 80:
                continue
            preds = []
            if cur > 0 and ins[cur - 1]['mn'] not in UNCOND and ins[cur - 1]['sym'] == ins[cur]['sym']:
                preds.append((cur - 1, 'fallthrough'))
            preds += [(p, 'taken') for p in into.get(cur, [])]
            for p, how in preds:
                mn = ins[p]['mn']
                if RE_CLOB.match(mn):
                    found = (p, how); break
                if how == 'taken' and mn.split('.')[0] != 'b' and not RE_BCC.match(mn):
                    continue
                if mn in WRITE or mn in CALLS:
                    continue
                if (p, how) not in seen:
                    seen.add((p, how)); todo.append((p, depth + 1))
        if found:
            p, how = found
            hits.append(dict(function=i['sym'], consumer='%x: %s %s' % (i['a'], i['mn'], i['ops']),
                             clobber='%x: %s %s' % (ins[p]['a'], ins[p]['mn'], ins[p]['ops']), edge=how))
    fn = functions(objdump, path)
    for h in hits:
        a = int(h['consumer'].split(':')[0], 16)
        owner = [n for x, n in fn if x <= a]
        h['label'] = h['function']; h['function'] = owner[-1] if owner else h['function']
        h['likely_data'] = likely_data(dict(h, function=h['label']))
    real = [h for h in hits if not h['likely_data']]
    return dict(file=path, instructions=len(ins), hazards=len(real), ignored_data_like=len(hits) - len(real),
                functions=sorted({h['function'] for h in real}), hits=real)

if __name__ == '__main__':
    out = [r for r in (scan(sys.argv[1], f) for f in sys.argv[2:]) if r]
    print(json.dumps(out, indent=1))
