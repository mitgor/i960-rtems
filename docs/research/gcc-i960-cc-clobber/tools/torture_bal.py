#!/usr/bin/env python3
"""Run gcc.c-torture/execute through an i960 gcc and the i960mini interpreter.

usage: torture.py GCC_PREFIX TESTDIR OUT.json FLAGS...
Each test is compiled with FLAGS, linked against a tiny C support file and libgcc
(soft-float multilib), and run until exit()/abort()/return from main or a step limit.
Statuses: pass, abort, exit<N>, compile, link, trap:<reason>, timeout.
"""
import json, struct, subprocess, sys, os, tempfile
from multiprocessing import Pool
from pathlib import Path
from i960mini import CPU, Trap, M32

SUPPORT = r'''
typedef unsigned int size_t;
void exit(int c){for(;;);} void abort(void){for(;;);} void __main(void){}
void *memcpy(void *d,const void *s,size_t n){char *a=d;const char *b=s;while(n--)*a++=*b++;return d;}
void *memmove(void *d,const void *s,size_t n){char *a=d;const char *b=s;if(a<b)while(n--)*a++=*b++;else{a+=n;b+=n;while(n--)*--a=*--b;}return d;}
void *memset(void *d,int c,size_t n){char *a=d;while(n--)*a++=c;return d;}
int memcmp(const void *x,const void *y,size_t n){const unsigned char *a=x,*b=y;while(n--){if(*a!=*b)return *a-*b;a++;b++;}return 0;}
size_t strlen(const char *s){size_t n=0;while(s[n])n++;return n;}
char *strcpy(char *d,const char *s){char *r=d;while((*d++=*s++));return r;}
char *strncpy(char *d,const char *s,size_t n){char *r=d;while(n&&(*d=*s)){d++;s++;n--;}while(n--)*d++=0;return r;}
int strcmp(const char *a,const char *b){while(*a&&*a==*b){a++;b++;}return (unsigned char)*a-(unsigned char)*b;}
int strncmp(const char *a,const char *b,size_t n){while(n&&*a&&*a==*b){a++;b++;n--;}return n?(unsigned char)*a-(unsigned char)*b:0;}
char *strcat(char *d,const char *s){char *r=d;while(*d)d++;while((*d++=*s++));return r;}
char *strchr(const char *s,int c){for(;;s++){if(*s==(char)c)return (char*)s;if(!*s)return 0;}}
char *strrchr(const char *s,int c){const char *r=0;for(;;s++){if(*s==(char)c)r=s;if(!*s)return (char*)r;}}
int abs(int x){return x<0?-x:x;} long labs(long x){return x<0?-x:x;}
static char heap[1<<18];static size_t hp;
void *malloc(size_t n){void *p=heap+hp;hp+=(n+15)&~15u;if(hp>sizeof heap)abort();return p;}
void *calloc(size_t a,size_t b){void *p=malloc(a*b);memset(p,0,a*b);return p;}
void free(void *p){} void *realloc(void *p,size_t n){void *q=malloc(n);if(p)memcpy(q,p,n);return q;}
int printf(const char *f,...){return 0;} int puts(const char *s){return 0;} int putchar(int c){return c;}
int fprintf(void *s,const char *f,...){return 0;} int fflush(void *s){return 0;}
'''

class Exit(Exception):
    pass

def load_elf(path, cpu):
    d = Path(path).read_bytes()
    phoff, = struct.unpack_from('<I', d, 28); phentsize, phnum = struct.unpack_from('<HH', d, 42)
    for i in range(phnum):
        t, off, va, pa, fsz, msz = struct.unpack_from('<6I', d, phoff + i * phentsize)
        if t == 1 and fsz:
            cpu.mem[va:va + fsz] = d[off:off + fsz]

def one(job):
    prefix, src, flags, work = job
    name = Path(src).stem
    o = work / (name + '.o'); elf = work / (name + '.elf')
    cc = [prefix + 'gcc', '-mrp', '-msoft-float', '-w', *flags]
    try:
        if subprocess.run(cc + ['-c', src, '-o', str(o)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120).returncode:
            return name, 'compile'
        if subprocess.run(cc + ['-nostdlib', '-Wl,-Ttext=0x10000', '-Wl,-e,_main', str(o), str(work / 'support.o'), '-lgcc', '-o', str(elf)],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120).returncode:
            return name, 'link'
        syms = {l.split()[-1]: int(l.split()[0], 16) for l in subprocess.check_output([prefix + 'nm', str(elf)], text=True).splitlines() if len(l.split()) == 3}
    except subprocess.TimeoutExpired:
        return name, 'compile'
    c = CPU(4 << 20)
    try:
        load_elf(elf, c)
        if os.environ.get('BAL_REWRITE'):
            # Enter every leaf procedure through its `bal' entry, as a relaxing COFF/b.out linker would:
            # rewrite `callx _f' (8 bytes) into `bal f.lf' followed by `mov g0,g0'.
            lf = {syms['_' + n[:-3]]: a for n, a in syms.items() if n.endswith('.lf') and '_' + n[:-3] in syms}
            tlo = min(syms.values()); thi = syms.get('_etext', max(syms.values()) + 0x1000)
            for ip in range(tlo & ~3, thi, 4):
                if c.rd(ip, 4) == 0x86003000 and c.rd(ip + 4, 4) in lf:
                    d = (lf[c.rd(ip + 4, 4)] - ip) & 0xfffffc
                    c.wr(ip, 4, 0x0b000000 | d); c.wr(ip + 4, 4, 0x5c801610)
    except Exception as e:
        return name, 'trap:load'
    def do_exit(cpu):
        raise Exit('pass' if cpu.r[16] == 0 else 'exit%d' % cpu.r[16])
    def do_abort(cpu):
        raise Exit('abort')
    c.hooks[syms['_exit']] = do_exit; c.hooks[syms['_abort']] = do_abort
    c.r[1] = 0x300000; c.r[31] = 0x300000 - 64
    try:
        c.run(syms['_main'], max_steps=3000000)
        st = 'pass' if c.r[16] == 0 else 'exit%d' % c.r[16]
    except Exit as e:
        st = str(e)
    except Trap as e:
        m = str(e)
        st = 'timeout' if m == 'step limit' else 'trap:' + ' '.join(m.split()[:3])
    except Exception as e:
        st = 'trap:py-' + type(e).__name__
    for f in (o, elf):
        try: os.unlink(f)
        except OSError: pass
    return name, st

if __name__ == '__main__':
    prefix, testdir, out, flags = sys.argv[1], Path(sys.argv[2]), sys.argv[3], sys.argv[4:]
    work = Path(tempfile.mkdtemp(prefix='torture-'))
    (work / 'support.c').write_text(SUPPORT)
    subprocess.run([prefix + 'gcc', '-mrp', '-msoft-float', '-O0', '-w', '-fno-builtin', '-c', str(work / 'support.c'), '-o', str(work / 'support.o')], check=True)
    jobs = [(prefix, str(f), flags, work) for f in sorted(testdir.glob('*.c'))]
    with Pool(4) as p:
        res = dict(p.map(one, jobs, chunksize=4))
    counts = {}
    for v in res.values():
        k = v.split(':')[0] if v.startswith('trap') else ('exit' if v.startswith('exit') else v)
        counts[k] = counts.get(k, 0) + 1
    json.dump(dict(compiler=prefix, flags=flags, tests=len(res), counts=counts, results=res), open(out, 'w'), indent=1)
    print(out, counts)
