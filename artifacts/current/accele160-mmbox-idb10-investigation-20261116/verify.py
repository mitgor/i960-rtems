#!/usr/bin/env python3
"""Verify bounded stock IDB bit-4 observation against a no-latch control."""
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parent

def read_case(prefix):
    qemu = (root / (prefix + 'qemu.log')).read_text(errors='replace').splitlines()
    emu = (root / (prefix + 'emu.log')).read_text(errors='replace').splitlines()
    events = [line for line in qemu if line.startswith('accele160 EXPLORE mmbox-idb10 ')]
    objects = [line for line in qemu if line.startswith('accele160 EXPLORE mmbox-object ')]
    steps = [line for line in emu if line.startswith('checkpoint bridge-step count=1000000')]
    if len(events) != 6 or len(objects) != 2 or len(steps) < 5:
        raise AssertionError(f'incomplete {prefix or "latch"} observation')
    event = dict(re.findall(r'([a-z]+)=([^ ]+)', events[0]))
    before = dict(re.findall(r'(\+\w+|root)=([^ ]+)', objects[0]))
    after = dict(re.findall(r'(\+\w+|root)=([^ ]+)', objects[1]))
    first = dict(re.findall(r'([a-z][a-z0-9-]*)=([^ ]+)', steps[-5]))
    slot = [line for line in qemu if line.startswith('accele160 EXPLORE memory-mailbox slot ')]
    if len(slot) != 1:
        raise AssertionError('missing guest command slot')
    raw = bytes.fromhex(slot[0].partition(' hex=')[2])
    if len(raw) != 64 or raw[0:4] != bytes.fromhex('01002050') or raw[21] != 1:
        raise AssertionError('not the captured GET_CTLR_INFO slot')
    if before['root'] != '0xc048e700' or before['+0c'] != '06340000' or \
       before['+50'] != 'c004fa50' or before != after:
        raise AssertionError('unexpected stock queue object')
    if event['mask'] != '0xfffffffb' or event['unmasked'] != '0x00000004' or \
       event['route'] != '0xc0000408' or first['mu-dispatch'] != '1' or \
       first['mmbox-bit4'] != '1':
        raise AssertionError('unmatched MU dispatch conditions')
    return {'local_before_step': event['local'],
            'ring_scans_first_million': int(first['mmbox-ring-scan']),
            'mu_dispatch_first_million': int(first['mu-dispatch']),
            'ring_dma': before['+0c'], 'ring_callback': before['+50'],
            'guest_slot_hex': raw.hex()}

latch = read_case('')
control = read_case('control-')
if latch['local_before_step'] != '0x00000012' or \
   control['local_before_step'] != '0x00000002' or \
   latch['ring_scans_first_million'] != 1 or \
   control['ring_scans_first_million'] != 0:
    raise AssertionError('bit-4 latch/control divergence missing')
receipt = {'gate': 'PASS', 'latch': latch, 'control': control,
           'scope': 'opt-in stock i960/QEMU observation, no ring completion',
           'physical_card_tested': False, 'safe_to_flash': False}
(root / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
print('stock_mmbox_idb10=PASS ring_scan_latch=1 control=0')
