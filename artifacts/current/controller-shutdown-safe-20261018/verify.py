#!/usr/bin/env python3
"""Replay card, firmware, command identity and shutdown receipts; no hardware IO."""
from pathlib import Path
import hashlib,json,re,tarfile
HERE=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
with tarfile.open(HERE/'acceptance.tar.xz') as t:
    a={m.name:t.extractfile(m).read() for m in t.getmembers() if m.isfile()}
module=sha(a['build/admit_command.ko'])
assert module=='313af2acae9e740dfb90e10e053beeca47efe9cfd5d0bfa74c1cdd07abd28c15'
source=sha(a['build/admit_command.c'])
assert source==sha((HERE.parents[2]/'host/accele160/ram_admit/admit_command.c').read_bytes())
firmware='1c4995ada54f944265c11f346177708351b4ff5a1003ba232f7e39b6a74b89bd'
for session,bundle in (('first-session','bundle'),('default-session','default-bundle')):
    m=json.loads(a[bundle+'/project/rtems/accele160/doom_dma/persistent-manifest.json'])
    assert m['admit_module_sha256']==module and m['admit_source_sha256']==source
    inventory=json.loads(a[bundle+'/bundle.json'])['files']
    assert inventory['inputs/admit_command.ko']==module
    assert inventory['project/host/accele160/ram_admit/admit_command.c']==source
    assert json.loads(a[session+'/run/preflight.json'])['modules']['admit']==module
    for index in (0,1):
        prefix=f'{session}/pre-{index}/'
        assert sha(a[prefix+'data.bin'])==firmware
        status=dict(p.split('=',1) for p in a[prefix+'status.txt'].decode().split())
        assert all(status[k]=='0' for k in ('status','residual','guard_changes'))
    rows=[json.loads(x) for x in a[session+'/run/persist/game-0001/live-frame-receipts.jsonl'].splitlines()]
    game=json.loads(a[session+'/run/games.json'])[0]
    assert game['idle_verified'] and game['frames']==len(rows)>=64 and game['wad_reads']==5045
    assert sum(r['paired_pio'] for r in rows)==32
    for row in rows:
        prefix=session+'/run/persist/game-0001/'
        raw=a[prefix+f'live-frames/frame-{row["generation"]:04d}.bin']
        cap=a[prefix+f'dma-frame-{row["generation"]:04d}.bin']
        assert sha(raw)==row['sha256']
        assert cap[:4096]==b'\xa5'*4096 and cap[4096:69632]==raw and cap[69664:]==b'\xa5'*8160
first=json.loads(a['first-session/run/result.json'])
assert first['frames']==first['dma_frames']==64 and first['full_audits_before']
assert first['grant_retained'] and first['claim_report'][5:7]==['0x45495551','0x00000000']
for i in range(1,33):
    raw=a[f'first-session/run/persist/game-0001/live-frames/frame-{i:04d}.bin']
    assert raw[:64768]==a[f'baseline/frame-{i:04d}.bin'][:64768]
status=a['admission-live.txt'].decode()
assert 'started=1 done=0' in status and 'monitor_paused=1' in status and 'submitted=1' in status
blocked=a['blocked-live.txt'].decode()
assert 'accele_ram_admit' in blocked and 'myrs_wq' not in blocked and '+events' not in blocked
shutdown=a['fixed-shutdown-events.txt'].decode()
assert 'Stopping timed out' not in shutdown
start=float(re.search(r'\[\s*([0-9.]+)\].*COMMAND=.*reboot',shutdown)[1])
end=float(re.search(r'\[\s*([0-9.]+)\].*Finished System Reboot',shutdown)[1])
assert 0<end-start<10
print(json.dumps(dict(module_sha256=module,first_card_frames=64,default_card_frames=575,
    paired_frames_each=32,firmware_readbacks=4,baseline_pixel_matches=32,
    systemd_shutdown_seconds=round(end-start,3),pending_command_pins_retained=True),indent=2))
