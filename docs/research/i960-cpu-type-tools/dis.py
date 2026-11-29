import sys,struct
sys.path.insert(0,sys.argv[0].rsplit('/',1)[0])
from memscan import OPS
REG={0x580:'notbit',0x581:'and',0x582:'andnot',0x583:'setbit',0x584:'notand',0x586:'xor',0x587:'or',0x588:'nor',0x589:'xnor',0x58a:'not',0x58b:'ornot',0x58c:'clrbit',0x58d:'notor',0x58e:'nand',0x58f:'alterbit',0x590:'addo',0x591:'addi',0x592:'subo',0x593:'subi',0x594:'cmpob',0x595:'cmpib',0x596:'cmpos',0x597:'cmpis',0x598:'shro',0x59a:'shrdi',0x59b:'shri',0x59c:'shlo',0x59d:'rotate',0x59e:'shli',0x5a0:'cmpo',0x5a1:'cmpi',0x5a2:'concmpo',0x5a3:'concmpi',0x5a4:'cmpinco',0x5a5:'cmpinci',0x5a6:'cmpdeco',0x5a7:'cmpdeci',0x5ac:'scanbyte',0x5ad:'bswap',0x5ae:'chkbit',0x5b0:'addc',0x5b2:'subc',0x5b4:'intdis',0x5b5:'inten',0x5cc:'mov',0x5d8:'eshro',0x5dc:'movl',0x5ec:'movt',0x5fc:'movq',0x600:'synmov',0x610:'atmod',0x612:'atadd',0x640:'spanbit',0x641:'scanbit',0x645:'modac',0x650:'modify',0x651:'extract',0x654:'modtc',0x655:'modpc',0x658:'intctl',0x659:'sysctl',0x65b:'icctl',0x65c:'dcctl',0x65d:'halt',0x660:'calls',0x66b:'mark',0x66c:'fmark',0x66d:'flushreg',0x66f:'syncf',0x670:'emul',0x671:'ediv',0x701:'mulo',0x708:'remo',0x70b:'divo',0x741:'muli',0x748:'remi',0x74b:'divi'}
def rn(r): return ('r%d'%r) if r<16 else ('g%d'%(r-16))
def dis(data,base,start,count):
    i=(start-base)//4
    out=[]
    for _ in range(count):
        w=struct.unpack_from('<I',data,i*4)[0]; a=base+i*4; op=w>>24; s=''
        if 0x58<=op<=0x7f:
            o=(op<<4)|((w>>7)&0xf); d=(w>>19)&31; s2=(w>>14)&31; s1=w&31
            m1=(w>>11)&1; m2=(w>>12)&1
            src1=str(s1) if m1 else rn(s1); src2=str(s2) if m2 else rn(s2)
            s='%s %s,%s,%s'%(REG.get(o,'reg%03x'%o),src1,src2,rn(d))
        elif op in OPS:
            reg=(w>>19)&31
            if w&0x1000:
                mode=(w>>10)&0xf; ab=(w>>14)&31
                if mode in (5,0xc,0xd,0xe,0xf):
                    disp=struct.unpack_from('<I',data,(i+1)*4)[0]; s='%s 0x%x(mode%x,%s),%s'%(OPS[op],disp,mode,rn(ab),rn(reg)); out.append('%08x %08x  %s'%(a,w,s)); i+=2; continue
                s='%s (mode%x,%s,idx %s),%s'%(OPS[op],mode,rn((w>>14)&31),rn(w&31),rn(reg))
            else:
                off=w&0xfff; ab=(w>>14)&31
                s='%s 0x%x%s,%s'%(OPS[op],off,('(%s)'%rn(ab)) if w&0x2000 else '',rn(reg))
        elif 0x08<=op<0x20:
            disp=w&0xfffffc; disp=disp-(1<<24) if disp&0x800000 else disp
            s='ctrl%02x -> %08x'%(op,a+disp)
        elif 0x20<=op<0x40:
            disp=w&0x1ffc; disp=disp-(1<<13) if disp&0x1000 else disp
            s='cobr%02x %s,%s -> %08x'%(op,((w>>19)&31) if w&0x2000 else rn((w>>19)&31),rn((w>>14)&31),a+disp)
        out.append('%08x %08x  %s'%(a,w,s)); i+=1
    return out
if __name__=='__main__':
    data=open(sys.argv[1],'rb').read(); print('\n'.join(dis(data,int(sys.argv[2],16),int(sys.argv[3],16),int(sys.argv[4]))))
