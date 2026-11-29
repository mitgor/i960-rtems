#!/usr/bin/env python3
"""Run the host32 build of the same play engine with the interpreter's key script and dump frames.
Derived from game/doom/play/test_native.py (no sanitizers, frames written to stderr).
usage: native_dump.py REPO BUILD(platform-host dir) NEWLIB WAD FRAMES KEYS OUTDIR"""
import sys, subprocess, struct, os
from pathlib import Path
repo, build, newlib, wad, frames, keys, outdir = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], int(sys.argv[5]), sys.argv[6], Path(sys.argv[7])
r = repo / 'game/doom'; s = (r / 'runtime/startup/native.c').read_text(); begin = s.index('static int mark('); end = s.index('\n#endif', begin)
ev = []
for item in filter(None, keys.split(',')):
    f, k = item.split(':'); ev.append((int(f), 1 if k[0] == '+' else 0, int(k[1:])))
table = ','.join('{%d,%d,%d}' % e for e in ev) or '{0,0,0}'
s = s[:begin] + '''static unsigned frames,next_event;
static const struct {unsigned frame,pressed,key;} events[]={%s};
static int mark(unsigned stage,unsigned x,unsigned y,unsigned z){
 if(stage==100){unsigned char*p=(void*)x;if(y!=65536||z!=frames+1)return 0;frames=z;syscall(4,2,p,64768);
 if(frames==%d){stop=1;return -1;}return 1;}
 if(stage==101){if(next_event<%d&&events[next_event].frame<=frames){unsigned e=next_event++;return 2+(events[e].pressed<<8)+events[e].key;}return 1;}
 return 1;
}''' % (table, frames, len(ev)) + s[end:]
s = s.replace('"checkpoint_log.h"', '"../runtime/startup/checkpoint_log.h"').replace('"../platform/platform.h"', '"../runtime/platform/platform.h"').replace('"../heap.h"', '"../runtime/heap.h"')
src = build / 'dump-native.c'; src.write_text(s)
flags = ['-m32', '-Os', '-fno-builtin', '-funsigned-char', '-D__SINGLE_THREAD__', '-DDOOM_CHECKPOINTS', '-DDOOM_VISIBLE', '-I' + str(r / 'play'), '-I' + str(newlib / 'newlib/libc/include'), '-g']
obj = build / 'dump-native.o'; subprocess.run(['gcc', *flags, '-c', str(src), '-o', str(obj)], check=True)
priv = build / 'dump-native-private.o'; subprocess.run(['objcopy', '--redefine-syms=' + str(build / 'rename.txt'), str(obj), str(priv)], check=True)
objs = [priv, build / 'doom-platform.o']
for c in [r / 'runtime/heap.c', repo / 'loader/segmented/arena.c']:
    o = build / ('dump-' + c.stem + '.o'); subprocess.run(['gcc', *flags, '-c', str(c), '-o', str(o)], check=True); objs.append(o)
exe = build / 'dump-native'; subprocess.run(['gcc', '-m32', '-no-pie', *map(str, objs), '-o', str(exe)], check=True)
run = subprocess.run([str(exe), wad, '0', str(build / 'dump.requests'), str(build / 'dump.checkpoints')], capture_output=True, timeout=600)
outdir.mkdir(parents=True, exist_ok=True); n = len(run.stderr) // 64768
for i in range(n): (outdir / ('frame%04d.bin' % (i + 1))).write_bytes(run.stderr[i * 64768:(i + 1) * 64768])
print('native rc', run.returncode, 'frames', n, 'stderr bytes', len(run.stderr))
