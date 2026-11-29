import sys, struct, json
from pathlib import Path
repo = Path('/home/user/i960-rtems')
sys.path.insert(0, str(repo/'host/accele160/readimage'))
from verify_full_dump import unpack
data = Path(sys.argv[1]).read_bytes()
desc = data[0xe0000:0xe0400]
count = struct.unpack_from('<H', desc, 10)[0]
regs=[]
for i in range(count):
    off,size=struct.unpack_from('<II',desc,32+64*i); regs.append((desc[40+64*i],off,size))
fw=[r for r in regs if r[0]==2][0]; base,size=fw[1],fw[2]
w=struct.unpack('<40I',data[base+size-0xa0:base+size])
rt,_=unpack(data[base+w[7]:base+size-0xa0])
out=Path(sys.argv[2]); out.mkdir(exist_ok=True)
(out/'runtime.bin').write_bytes(rt)
(out/'loader.bin').write_bytes(data[base+w[4]:base+w[4]+w[3]])
(out/'bootblock.bin').write_bytes(data[0xf0000:0x100000])
print(json.dumps(dict(regions=regs,runtime_dst=hex(w[8]),runtime_len=len(rt),runtime_entry=hex(w[2]),loader_dst=hex(w[5]),loader_entry=hex(w[1]))))
