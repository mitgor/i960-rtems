#!/usr/bin/env python3
"""Select the corrected clone without changing browser transport or card inputs."""
from pathlib import Path
import hashlib,json,shutil
root=Path('/home/mit/i960-shutdown-safe-20261018')
gateway=Path('/home/mit/i960-doom-stream-20261018')
owner=gateway/'owner-launcher'
manifest=gateway/'gateway-manifest.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads(manifest.read_text())
for name,digest in m.items():assert sha(gateway/name)==digest, 'gateway identity: '+name
assert '/home/mit/i960-key-fifo-20261018/bundle' in owner.read_text(), 'owner changed independently'
assert not (root/'owner-launcher-before').exists(), 'already activated'
for name,digest in json.loads((root/'default-bundle/bundle.json').read_text())['files'].items():
    assert sha(root/'default-bundle'/name)==digest, 'bundle identity: '+name
shutil.copy2(owner,root/'owner-launcher-before')
shutil.copy2(manifest,root/'gateway-manifest-before.json')
bundle=root/'default-bundle'
owner.write_text('#!/bin/sh\nexec sudo -n /usr/bin/python3 '+str(bundle/'project/game/doom/play/accele160/launch.py')+' --bundle '+str(bundle)+' "$@"\n')
owner.chmod(0o755)
m['owner-launcher']=sha(owner)
manifest.write_text(json.dumps(m,indent=2)+'\n')
print('Existing streaming launcher now selects the corrected FIFO bundle; originals backed up.')
