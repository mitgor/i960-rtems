#!/usr/bin/env python3
"""List objects whose .text differs between two object directories or two archives."""
import subprocess, sys, tempfile, os
from pathlib import Path
oc, a, b = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
def members(p):
    if p.is_dir():
        return {f.name: f for f in p.glob('*.o')}
    d = Path(tempfile.mkdtemp()); subprocess.run([oc.replace('objcopy', 'ar'), 'x', str(p.resolve())], cwd=d, check=True)
    return {f.name: f for f in d.iterdir()}
def text(f):
    return subprocess.run([oc, '-O', 'binary', '-j', '.text', str(f), '/dev/stdout'], capture_output=True).stdout
A, B = members(a), members(b)
diff = sorted(n for n in A if n in B and text(A[n]) != text(B[n]))
print(len(A), 'objects;', len(diff), 'differ:', ' '.join(diff))
