#!/usr/bin/env python3
"""Clone the existing FIFO owner bundle; keep every unrelated input pinned."""
from pathlib import Path
import hashlib,json,shutil
root=Path('/home/mit/i960-shutdown-safe-20261018')
src=Path('/home/mit/i960-key-fifo-20261018/bundle')
dst=root/'default-bundle'
assert not dst.exists(), 'destination already exists'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
original=json.loads((src/'bundle.json').read_text())
for name,digest in original['files'].items():
    assert sha(src/name)==digest, 'baseline identity: '+name
shutil.copytree(src,dst)
source=dst/'project/host/accele160/ram_admit/admit_command.c'
source.parent.mkdir(parents=True,exist_ok=True)
shutil.copy2(root/'build/admit_command.c',source)
shutil.copy2(root/'build/admit_command.ko',dst/'inputs/admit_command.ko')
manifest=dst/'project/rtems/accele160/doom_dma/persistent-manifest.json'
m=json.loads(manifest.read_text())
m['admit_module_sha256']=sha(dst/'inputs/admit_command.ko')
m['admit_source_sha256']=sha(source)
manifest.write_text(json.dumps(m,indent=2)+'\n')
bridge=dst/'project/rtems/accele160/doom_dma/run_bridge.py'
s=bridge.read_text()
assert s.count('for n,want in MODULES.items():')==1
assert s.count('modules=MODULES')==1
assert s.count('for n in MODULES:')==1
assert s.count('    keyboard_fifo_schema=0\n')==1
s=s.replace('    keyboard_fifo_schema=0\n','    modules=dict(MODULES)\n    keyboard_fifo_schema=0\n')
needle='        fps_manifest=json.loads(a.fps_manifest.read_text())\n'
assert s.count(needle)==1
s=s.replace(needle,needle+"        need(fps_manifest['admit_source_sha256']==sha((ROOT/'host/accele160/ram_admit/admit_command.c').read_bytes()),'admission source identity')\n        modules['admit']=fps_manifest['admit_module_sha256']\n")
s=s.replace('for n,want in MODULES.items():','for n,want in modules.items():').replace('modules=MODULES','modules=modules').replace('for n in MODULES:','for n in modules:')
compile(s,str(bridge),'exec')
bridge.write_text(s)
files={str(p.relative_to(dst)):sha(p) for p in sorted(dst.rglob('*')) if p.is_file() and p.name!='bundle.json' and '__pycache__' not in p.parts}
changed=[k for k,v in files.items() if original['files'].get(k)!=v]
assert set(changed)=={'inputs/admit_command.ko','project/host/accele160/ram_admit/admit_command.c','project/rtems/accele160/doom_dma/persistent-manifest.json','project/rtems/accele160/doom_dma/run_bridge.py'},changed
assert not set(original['files'])-set(files)
cfg=dict(original,files=files)
(dst/'bundle.json').write_text(json.dumps(cfg,indent=2)+'\n')
(root/'default-bundle-delta.json').write_text(json.dumps(dict(baseline=str(src),changed=changed),indent=2)+'\n')
print((root/'default-bundle-delta.json').read_text())
