import sys, struct, collections
OPS={0x80:'ldob',0x82:'stob',0x84:'bx',0x85:'balx',0x86:'callx',0x88:'ldos',0x8a:'stos',0x8c:'lda',0x90:'ld',0x92:'st',0x98:'ldl',0x9a:'stl',0xa0:'ldt',0xa2:'stt',0xb0:'ldq',0xb2:'stq',0xc0:'ldib',0xc2:'stib',0xc8:'ldis',0xca:'stis'}
def scan(data, base):
    n=len(data)//4; refs=[]
    i=0
    while i<n:
        w=struct.unpack_from('<I',data,i*4)[0]; op=w>>24
        if op>=0x80 and op in OPS:
            if w&0x1000:   # MEMB
                mode=(w>>10)&0xf
                if mode in (0x5,0xc,0xd,0xe,0xf) and i+1<n:
                    disp=struct.unpack_from('<I',data,(i+1)*4)[0]
                    abase=(w>>14)&0x1f; reg=(w>>19)&0x1f
                    refs.append((base+i*4,OPS[op],mode,abase,reg,disp))
                    i+=2; continue
        i+=1
    return refs
if __name__=='__main__':
    data=open(sys.argv[1],'rb').read(); base=int(sys.argv[2],16)
    lo=int(sys.argv[3],16); hi=int(sys.argv[4],16)
    c=collections.Counter()
    for a,op,mode,ab,reg,disp in scan(data,base):
        if lo<=disp<hi and mode in (0xc,0xd):
            print('%08x %-5s mode=%x abase=g%d/r? reg=%d addr=%08x'%(a,op,mode,ab,reg,disp)); c[disp]+=1
    print('distinct',len(c))
