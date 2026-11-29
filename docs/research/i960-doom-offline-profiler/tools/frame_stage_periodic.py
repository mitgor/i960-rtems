#!/usr/bin/env python3
"""Exercise real RC1 and ENG1 v2 frame callbacks at their linked addresses."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import sys

from frame_stage_cost import ROOT, RELEASE, SHA256, SOURCE, SIZE, STAGE, PAGE, fnv
from i960fast import CPU, Stop
sys.path.insert(0, str(ROOT / 'host/accele160/doom_native'))
from run_browser import checksum_interval, verify_frame

NEW = ROOT / 'artifacts/experiments/accele160-interactive-frame-checks/ram1'
NEW_SHA = '0e685ae7863c9993718bcaa3b01434ee93afde9b61b2da679d26070be5be7a91'
BASE = 0xc0710000
ENG = 0xc0705300


class Code:
    def __init__(self, data):
        self.data = data

    def __getitem__(self, address):
        assert BASE <= address < BASE + 0x2000
        return self.data[address - BASE]


def replay(frames, version, benchmark):
    binary = ((NEW if version == 2 else RELEASE) / 'runner-page.bin').read_bytes()
    assert hashlib.sha256(binary).hexdigest() == (NEW_SHA if version == 2 else SHA256)
    cpu = CPU(0x2000, BASE, 0x2000)
    cpu.mem = Code(binary)
    cpu.hook_base = 1 << 32
    run_flag = 0xc0782b78 if version == 2 else 0xc0782b08
    interval = checksum_interval(version, 256 if benchmark else 0)
    words = {run_flag: 1}
    if version == 2:
        # Execute the compiled startup interval validation/latch through READY.
        def ready(address, value):
            words[address] = value
            if address == ENG + 12:
                raise Stop()
        cpu.mmio = lambda a: words.get(a, 0)
        cpu.mmio_write = ready
        for invalid in (0, 2, 31, 33):
            words[ENG + 112] = invalid
            cpu.run(BASE + 0xba4, 100)
            assert cpu.r[16] == 0x9601b002 and ENG + 116 not in words
        words[ENG + 112] = interval
        try:
            cpu.run(BASE + 0xba4, 100)
        except Stop:
            pass
        assert (words[ENG+116], words[ENG+4], words[ENG+12]) == (interval, 2, 1)
    counts = Counter()
    checked_count = 0
    frame_stream = hashlib.sha256()
    # Include policy selection and generation store on both paths. End before
    # first publication sync; the callback itself runs through publication/ACK.
    stop_offset = 0x888 if version == 2 else 0x840
    for idx, frame in enumerate(frames):
        generation = idx + 1
        source = SOURCE + SIZE * (idx % 2)
        reads = writes = 0
        staged = bytearray(b'\xa5' * (2 * SIZE))
        verified = []
        def load(a):
            nonlocal reads
            if source <= a < source + SIZE:
                assert a == source + 4 * reads
                reads += 1
                return struct.unpack_from('<I', frame, a - source)[0]
            return words.get(a, 0)

        def store(a, value):
            nonlocal writes
            if STAGE <= a < STAGE + 2 * SIZE:
                page, within = divmod(writes * 4, PAGE)
                at = page * 2 * PAGE + within
                assert page < 16 and a == STAGE + at
                struct.pack_into('<I', staged, at, value)
                writes += 1
                return
            words[a] = value
            if a == ENG + 24:
                assert value == generation and reads == writes == SIZE // 4
                assert words[ENG+12] == 3 and words[ENG+32] == STAGE
                copied = b''.join(staged[i:i+PAGE] for i in range(0, 2*SIZE, 2*PAGE))
                assert copied == frame
                assert all(staged[i:i+PAGE] == b'\xa5'*PAGE for i in range(PAGE,2*SIZE,2*PAGE))
                calls = []
                def digest(data):
                    calls.append(1)
                    return fnv(data)
                checked = verify_frame(copied, value, words[ENG+36], interval, digest)
                assert bool(calls) == checked == (interval == 1 or value == 1 or value % 32 == 0)
                verified.append(checked)
                frame_stream.update(copied)
                words[ENG+28] = value  # immediate modeled host ACK
        cpu.mmio, cpu.mmio_write = load, store
        cpu.r = [0] * 36
        cpu.r[1] = 0xc06e0000
        cpu.r[16:20] = 100, source, SIZE, generation
        region = slice(0x7b4 // 4, stop_offset // 4)
        before = sum(cpu.cnt[region])
        cpu.run(BASE + 0x6a0, 500000)
        assert len(verified) == 1 and cpu.r[16] == 1
        checked_count += verified[0]
        counts[('checked' if verified[0] else 'unchecked', sum(cpu.cnt[region])-before)] += 1
    return dict(frames=len(frames), checked=checked_count, interval=interval,
                staged_stream_sha256=frame_stream.hexdigest(), counts=[
                    dict(path=p, instructions=n, occurrences=c) for (p,n),c in sorted(counts.items())])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('slots', type=Path, nargs='*')
    args = p.parse_args()
    inputs = [s.read_bytes() for s in args.slots] or [bytes(range(256))*256]
    assert all(len(f) == SIZE for f in inputs)
    frames = [inputs[i % len(inputs)] for i in range(256)]
    results = {name:replay(frames, v, bench) for name,v,bench in
               [('rc1',1,True),('benchmark',2,True),('interactive',2,False)]}
    assert len({r['staged_stream_sha256'] for r in results.values()}) == 1
    print(json.dumps(results, indent=2))
