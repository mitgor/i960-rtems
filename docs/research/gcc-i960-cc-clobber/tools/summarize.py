#!/usr/bin/env python3
"""Scan a stock and a patched object directory; report hazards and which objects differ."""
import json, subprocess, sys, hashlib
from pathlib import Path
from cc_hazard_scan import scan
objdump, stock, patched, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
rows = []; th = tp = 0; diff = []
def text(p):
    return subprocess.check_output([objdump.replace('objdump', 'objcopy'), '-O', 'binary', '-j', '.text', str(p), '/dev/stdout'])
for o in sorted(stock.glob('*.o')):
    a = scan(objdump, str(o)); b = scan(objdump, str(patched / o.name))
    ta, tb = text(o), text(patched / o.name)
    th += a['hazards']; tp += b['hazards']
    if ta != tb:
        diff.append(o.name)
    if a['hazards'] or b['hazards'] or ta != tb:
        rows.append(dict(object=o.name, stock_hazards=a['hazards'], patched_hazards=b['hazards'], stock_functions=a['functions'],
                         text_bytes_stock=len(ta), text_bytes_patched=len(tb), text_differs=ta != tb, stock_hits=a['hits'], patched_hits=b['hits']))
r = dict(stock_dir=str(stock), patched_dir=str(patched), objects=len(list(stock.glob('*.o'))), stock_hazards=th, patched_hazards=tp,
         objects_with_different_text=diff, total_text_stock=sum(len(text(o)) for o in stock.glob('*.o')),
         total_text_patched=sum(len(text(o)) for o in patched.glob('*.o')), rows=rows)
Path(out).write_text(json.dumps(r, indent=1))
print(json.dumps({k: v for k, v in r.items() if k != 'rows'}))
for x in rows:
    if x['stock_hazards'] or x['patched_hazards']:
        print(' ', x['object'], x['stock_hazards'], x['patched_hazards'], x['stock_functions'])
