#!/usr/bin/env python3
"""Compare doomrun.py result files against a reference: frame equality and per-frame metrics."""
import json, sys, glob, os
ref = json.load(open(sys.argv[1])); rh = [x['hash'] for x in ref['per_frame']]
rows = []
for f in sorted(sys.argv[2:], key=lambda p: int(''.join(c for c in os.path.basename(p).split('-')[0] if c.isdigit()) or 0)):
    j = json.load(open(f)); h = [x['hash'] for x in j['per_frame']]
    same = sum(a == b for a, b in zip(h, rh)); first = next((i + 1 for i, (a, b) in enumerate(zip(h, rh)) if a != b), None)
    w = j['per_frame_window']; lo, hi = j['est_ms_per_frame']
    rows.append(dict(variant=os.path.basename(f)[:-5], status=j['status'], frames=len(h), identical_frames=same, first_difference=first,
                     insns=round(w['steps']), loads=round(w['loads']), stores=round(w['stores']), dmiss=round(w['dmiss_rd']), imiss=round(w['imiss']),
                     calls=round(w['calls']), est_ms_lo=round(lo, 2), est_ms_hi=round(hi, 2)))
print('%-22s %5s %7s %8s %7s %6s %6s %6s %6s %12s' % ('variant', 'same', '1stdiff', 'insns', 'loads', 'stores', 'dmiss', 'imiss', 'calls', 'est ms'))
for r in rows:
    print('%-22s %5d %7s %8d %7d %6d %6d %6d %6d %5.1f-%5.1f' % (r['variant'], r['identical_frames'], r['first_difference'], r['insns'], r['loads'], r['stores'], r['dmiss'], r['imiss'], r['calls'], r['est_ms_lo'], r['est_ms_hi']))
json.dump(rows, open('variants-summary.json', 'w'), indent=1)
