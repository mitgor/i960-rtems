#!/usr/bin/env python3
"""Replay the archived board-byte capture without accessing the card."""
import hashlib
import json
from pathlib import Path
import struct
import sys

IMAGE_SHA = '1c4995ada54f944265c11f346177708351b4ff5a1003ba232f7e39b6a74b89bd'
PROBE_SHA = '1d33a4f2299bcdf6433f1aafe179180068b7e904c1ea49472e46ba87f2eb50fb'
PAGE = 4096


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fields(path):
    return dict(part.split('=', 1) for part in path.read_text().split())


def verify(root):
    result = json.loads((root / 'board-id/result.json').read_text())
    preflight = json.loads((root / 'board-id/preflight.json').read_text())
    need(result['boot_id'] == preflight['boot_id'], 'boot mismatch')
    need(preflight['image_sha256'] == IMAGE_SHA and
         preflight['probe_sha256'] == PROBE_SHA, 'input identity')
    need(len(result['runs']) == 2, 'two calls required')
    for i in (0, 1):
        read = root / f'rawflash-{i}'
        request = json.loads((read / 'request.json').read_text())
        receipt = json.loads((read / 'result.json').read_text())
        status = fields(read / 'status.txt')
        data = (read / 'data.bin').read_bytes()
        need(request['boot_id'] == result['boot_id'] and
             request['selector'] == 9 and request['length'] == len(data) == 1048576 and
             sha(data) == receipt['sha256'] == IMAGE_SHA and
             all(status.get(k) == '0' for k in ('status', 'residual', 'guard_changes')),
             f'full flash read {i}')
    before = (root / 'board-id/page-before.bin').read_bytes()
    final = (root / 'board-id/page-after-release.bin').read_bytes()
    owner_before = (root / 'board-id/owner-before.bin').read_bytes()
    owner_after = (root / 'board-id/owner-after.bin').read_bytes()
    need(len(before) == len(final) == len(owner_before) == len(owner_after) == PAGE,
         'capture sizes')
    need(final[:0x820] == before[:0x820] and final[0x830:] == before[0x830:] and
         struct.unpack_from('<4I', final, 0x820) ==
         (0x45455246, 0x16161051, result['grant'], 0x80000),
         'release changed loader page outside its report')
    need(owner_before[0x2a0:0xaa0] == owner_after[0x2a0:0xaa0], 'allocator restoration')
    need((root / 'board-id/stage-before.bin').stat().st_size == PAGE,
         'staging capture size')
    observed = []
    for ordinal, run in enumerate(result['runs'], 1):
        path = root / f'board-id/run-{ordinal}'
        page = (path / 'page-after.bin').read_bytes()
        stage = (path / 'stage-readback.bin').read_bytes()
        owner = (path / 'owner-after.bin').read_bytes()
        need(len(page) == len(stage) == len(owner) == PAGE, 'run capture size')
        need(owner[0x2a0:0xaa0] == (root / 'board-id/owner-reserved.bin').read_bytes()[0x2a0:0xaa0],
             'allocator changed during call')
        need(sha(stage) == run['page_sha256'] and sha(stage[:52]) == PROBE_SHA,
             'staged executable differs')
        words = struct.unpack_from('<7I', page, 0xa20)
        need(list(words) == run['report'] and
             words[:3] == (0x314e5552, 0x161610d1, 0x31454e4f) and
             words[6] == run['board_byte'] and words[6] & 31 == run['board_selector'] and
             0 <= words[6] <= 255, 'report mismatch')
        for status_name in ('copy', 'digest', 'ram-admit'):
            status = fields(path / f'{status_name}-status.txt')
            need(status.get('done') == '1' and status.get('status') == '0' and
                 status.get('residual') == '0', f'{status_name} failed')
        for label in ('bad-hash', 'bad-entry', 'bad-nonce'):
            negative = path / label
            status = fields(negative / 'ram-admit-status.txt')
            rejected = (negative / 'page.bin').read_bytes()
            need(status.get('done') == '1' and status.get('status') == '2' and
                 status.get('residual') == '0' and len(rejected) == PAGE and
                 rejected[0xa20:0xa3c] == b'\xa5' * 28,
                 f'{label} was not rejected cleanly')
        observed.append(words[6])
    need(observed[0] == observed[1], 'independent calls disagree')
    for status_name in ('reserve', 'release'):
        status = fields(root / f'board-id/{status_name}-status.txt')
        need(status.get('done') == '1' and status.get('status') == '0' and
             status.get('residual') == '0', f'{status_name} failed')
    need(result['full_audits'] and result['page_restored'] and
         result['owners_restored'] and result['staging_restored'], 'runner audit failed')
    return observed[0]


if __name__ == '__main__':
    print(f'board_byte=0x{verify(Path(sys.argv[1])):02x}')
