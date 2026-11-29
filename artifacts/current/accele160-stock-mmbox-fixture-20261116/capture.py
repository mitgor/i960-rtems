#!/usr/bin/env python3
"""Pin observed stock memory-mailbox bytes from two saved local replays."""
import hashlib
import json
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / 'artifacts/current/accele160-mmbox-idb10-investigation-20261116'
DRIVER = ROOT / 'artifacts/current/accele160-ping-handler-20261016'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def parse_run(prefix):
    qemu = (SOURCE / (prefix + 'qemu.log')).read_text(errors='replace')
    rom = json.loads((SOURCE / (prefix + 'rom.json')).read_text())
    assert [x['ioctl'] for x in rom['mailbox_requests']] == [1, 17, 21, 208, 45, 142]
    setup = bytes.fromhex(rom['mailbox_bytes_hex'][5])
    slot_matches = re.findall(
        r'EXPLORE memory-mailbox slot dma=0x([0-9a-f]+) hex=([0-9a-f]{128})',
        qemu)
    assert len(slot_matches) == 1
    slot_dma, slot_hex = slot_matches[0]
    slot = bytes.fromhex(slot_hex)
    obj_matches = re.findall(r'EXPLORE mmbox-object phase=before-idb10 root=0x([0-9a-f]+) ((?:\+[0-9a-f]{2}=[0-9a-f]{8} ?)+)', qemu)
    assert len(obj_matches) == 1
    obj_addr, obj_text = obj_matches[0]
    words = {int(i, 16): int(v, 16) for i, v in re.findall(r'\+([0-9a-f]{2})=([0-9a-f]{8})', obj_text)}
    assert sorted(words) == list(range(0, 0x6c, 4))
    return {'setup': setup, 'slot': slot, 'slot_dma': int(slot_dma, 16),
            'obj_root': int(obj_addr, 16), 'obj_words': words}


def main():
    positive = parse_run('')
    control = parse_run('control-')
    setup = positive['setup']
    slot = positive['slot']
    slot_control = control['slot']
    assert len(setup) == len(slot) == len(slot_control) == 64
    assert setup[0:4] == bytes.fromhex('01002040') and setup[21:23] == b'\x8e\x01'
    assert slot[0:8] == bytes.fromhex('01002050ec030000')
    assert slot[21] == 1
    assert struct.unpack_from('<Q', slot, 32)[0] == 0x0611c800
    assert struct.unpack_from('<I', slot, 40)[0] == 1004
    assert [i for i, (a, b) in enumerate(zip(slot, slot_control)) if a != b] == [0x21]
    setup_differences = [i for i, (a, b) in enumerate(
        zip(setup, control['setup'])) if a != b]
    assert setup_differences == [0x19, 0x29]
    assert control['obj_words'][0x0c] == positive['obj_words'][0x0c]
    assert control['obj_words'][0x50] == positive['obj_words'][0x50]
    assert positive['obj_words'][0x0c] == positive['slot_dma']
    assert positive['obj_words'][0x00] == 0x8000
    assert positive['obj_words'][0x04] == 0x1000
    assert positive['obj_words'][0x08] == 0x400
    assert positive['obj_words'][0x50] == 0xc004fa50
    assert positive['obj_words'][0x58] == 0xc004ec60
    assert positive['obj_words'][0x1c] == struct.unpack_from('<Q', setup, 40)[0]
    assert positive['obj_words'][0x2c] == struct.unpack_from('<Q', setup, 24)[0]
    (HERE / 'set-mem-mbox-stock-request.bin').write_bytes(setup)
    (HERE / 'first-command-slot.bin').write_bytes(slot)
    (HERE / 'control-command-slot.bin').write_bytes(slot_control)
    obj = b''.join(struct.pack('<I', positive['obj_words'][i]) for i in range(0, 0x6c, 4))
    (HERE / 'stock-mailbox-object.bin').write_bytes(obj)
    record = {
        'scope': 'saved stock i960/QEMU and Debian myrs guest, exploratory model',
        'physical_card_tested': False,
        'safe_to_flash': False,
        'observed': {
            'setup_request_file': 'set-mem-mbox-stock-request.bin',
            'setup_request_sha256': sha(setup),
            'control_setup_differing_offsets': setup_differences,
            'setup_request': {
                'id': struct.unpack_from('<H', setup, 0)[0],
                'opcode': setup[2], 'control': setup[3], 'ioctl': setup[21],
                'cmd_ring_size_kib': setup[4],
                'status_ring_size_kib': setup[5],
                'health_size_kib': setup[22],
                'health_dma': struct.unpack_from('<Q', setup, 24)[0],
                'cmd_ring_dma': struct.unpack_from('<Q', setup, 32)[0],
                'status_ring_dma': struct.unpack_from('<Q', setup, 40)[0],
            },
            'first_slot_file': 'first-command-slot.bin',
            'first_slot_sha256': sha(slot),
            'first_slot': {
                'id': struct.unpack_from('<H', slot, 0)[0],
                'opcode': slot[2], 'control': slot[3],
                'transfer_bytes': struct.unpack_from('<I', slot, 4)[0],
                'ioctl': slot[21],
                'output_dma': struct.unpack_from('<Q', slot, 32)[0],
                'output_bytes': struct.unpack_from('<I', slot, 40)[0],
            },
            'control_slot_file': 'control-command-slot.bin',
            'control_slot_sha256': sha(slot_control),
            'control_differing_offsets': [0x21],
            'object_file': 'stock-mailbox-object.bin',
            'object_sha256': sha(obj),
            'object_root': positive['obj_root'],
            'object_fields': {f'+0x{k:02x}': v for k, v in positive['obj_words'].items()},
            'bit4_latch_result': 'ring scanner c004fa50 entered once in first million instructions',
            'no_latch_result': 'same MU dispatcher window, zero ring scanner entries',
            'status_entry_bytes_observed': None,
            'output_1004_bytes_observed': None,
            'health_buffer_bytes_observed': None,
        },
        'schema_from_saved_linux_source_and_stock_disassembly': {
            'status_entry_bytes': 8,
            'status_entry_layout': {'id_u16_le': [0, 1], 'status_u8': 2,
                                    'sense_len_u8': 3, 'residual_s32_le': [4, 7]},
            'status_entries': 512,
            'command_entry_bytes': 64,
            'command_entries': 512,
            'status_ODB_bit': 2,
            'driver_source_sha256': sha((DRIVER / 'myrs.c').read_bytes()),
            'driver_header_sha256': sha((DRIVER / 'myrs.h').read_bytes()),
            'source_is_same_as_debian_module': 'not byte-verified',
        },
    }
    (HERE / 'fixture.json').write_text(json.dumps(record, indent=2) + '\n')
    print('stock_mmbox_fixture=PASS slot_sha=' + sha(slot))


if __name__ == '__main__':
    main()
