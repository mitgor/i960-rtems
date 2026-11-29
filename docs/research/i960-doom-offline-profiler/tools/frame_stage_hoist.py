#!/usr/bin/env python3
"""Run the complete RC1 and hoisted staging loops against identical full slots."""
import argparse
import hashlib
import json
from pathlib import Path

from frame_stage_cost import END, FIRST, RELEASE, ROOT, SHA256, SIZE, execute

CANDIDATE = ROOT / 'artifacts/experiments/accele160-frame-fnv-hoist/ram1'
HOIST_SHA = 'd500c5ebeef3bf69944b60b7294e953b2938850e97c28b752c188f1750fa6b4e'


def measure(directory, digest, constants, inputs):
    image = (directory / 'runner-page.bin').read_bytes()
    if hashlib.sha256(image).hexdigest() != digest:
        raise ValueError(f'unexpected runner in {directory}')
    counts = None
    stream = hashlib.sha256()
    for i, frame in enumerate(inputs):
        # Both binaries have the same interval, source argument and FNV register.
        cpu, reads, writes = execute(image[FIRST:END], frame, i % 2, 'combined')
        stream.update(cpu.r[5].to_bytes(4, 'little'))
        observed = dict(instructions=cpu.steps, word_reads=reads, word_writes=writes,
                        prime_loads=cpu.cnt[(constants[0]-FIRST)//4],
                        mask_loads=cpu.cnt[(constants[1]-FIRST)//4],
                        multiplies=sum(cpu.cnt[(pc-FIRST)//4] for pc in (0x7ec,0x80c,0x814,0x820)))
        if counts is not None and observed != counts:
            raise ValueError('data-dependent staging instruction count')
        counts = observed
    return dict(sha256=digest, per_frame=counts, checksum_stream_sha256=stream.hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frames', nargs='*', type=Path, help='ordered complete 64 KiB slots')
    args = parser.parse_args()
    inputs = [bytes(SIZE), bytes((i ^ (i >> 8) ^ (i >> 12)) & 255 for i in range(SIZE))]
    inputs.extend(path.read_bytes() for path in args.frames)
    if any(len(f) != SIZE for f in inputs):
        parser.error('expected full 65,536-byte slots')
    baseline = measure(RELEASE, SHA256, (0x7e0, 0x7d8), inputs)
    hoisted = measure(CANDIDATE, HOIST_SHA, (0x7bc, 0x7c4), inputs)
    assert baseline['checksum_stream_sha256'] == hoisted['checksum_stream_sha256']
    a, b = baseline['per_frame'], hoisted['per_frame']
    assert a['prime_loads'] == a['mask_loads'] == SIZE // 4
    assert b['prime_loads'] == b['mask_loads'] == 1
    assert a['multiplies'] == b['multiplies'] == SIZE
    saved = a['instructions'] - b['instructions']
    assert saved == 2 * (SIZE // 4 - 1)
    print(json.dumps(dict(full_slots=len(inputs), inputs_sha256=hashlib.sha256(b''.join(inputs)).hexdigest(),
                          original=baseline, hoisted=hoisted, saved_per_frame=saved,
                          percent_saved=100 * saved / a['instructions']), indent=2))


if __name__ == '__main__':
    main()
