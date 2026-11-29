#!/usr/bin/env python3
"""Measure the released RC1 frame-staging loop with the project's i960 interpreter."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

from i960fast import CPU

ROOT = Path(__file__).resolve().parents[4]
RELEASE = ROOT / 'artifacts/current/accele160-doom-v43-rc1/ram1'
SHA256 = 'afbe5a28507de84cfa89bf6b0d8f1aa03500ed11f6bc607b065a89e90240c6dd'
FIRST, END = 0x7bc, 0x840  # runner offsets after bounds checks through the last loop branch
SOURCE = 0xc0810000 + 710784  # relocated doom_platform_frames[0]
STAGE = 0xc07d1000
PAGE = 4096
SIZE = 65536
# Instruction starts, excluding the 32-bit displacement words of long lda encodings.
LONG = {0x7c4, 0x7e0, 0x828, 0x830}
HASH = {0x7d8, 0x7dc, 0x7e0, 0x7e8, 0x7ec, 0x7f0, 0x7f8, 0x800, 0x804,
        0x808, 0x80c, 0x810, 0x814, 0x818, 0x81c, 0x820}
MULTIPLY = {0x7ec, 0x80c, 0x814, 0x820}
# g3 holds the staging destination. Nothing in the checksum uses it.
DEST = {0x7c4, 0x7f4, 0x828}
BRANCH = {0x824: 0x7d4, 0x83c: 0x7cc}


def program(image, mode):
    """The two controls omit independent work and rebase the two COBR back edges."""
    skipped = HASH if mode == 'copy_only' else DEST if mode == 'hash_only' else set()
    pc, code, mapping = FIRST, bytearray(), {}
    while pc < END:
        size = 8 if pc in LONG else 4
        if pc not in skipped:
            mapping[pc] = len(code)
            code.extend(image[pc:pc + size])
        pc += size
    for branch, target in BRANCH.items():
        at = mapping[branch]
        word, = struct.unpack_from('<I', code, at)
        delta = mapping[target] - at
        assert -(1 << 12) <= delta < 0 and delta % 4 == 0
        struct.pack_into('<I', code, at, (word & ~0x1ffc) | (delta & 0x1ffc))
    if mode == 'combined':
        assert code == image[FIRST:END]
    return code, mapping


def fnv(frame):
    h = 2166136261
    for byte in frame:
        h = ((h ^ byte) * 16777619) & 0xffffffff
    return h


def execute(code, frame, slot, mode):
    # Fetch at a low alias; all original data addresses go through checked callbacks.
    entry = 0x1000
    cpu = CPU(0x2000, entry, len(code))
    cpu.mem[entry:entry + len(code)] = code
    cpu.hook_base = entry + len(code)
    cpu.hooks[cpu.hook_base] = lambda _: None
    source = SOURCE + slot * SIZE
    cpu.r[6] = source
    cpu.r[5] = 2166136261
    staged = bytearray(b'\xa5' * (2 * SIZE))
    reads = writes = 0

    def read(address):
        nonlocal reads
        assert reads < SIZE // 4 and address == source + reads * 4
        value, = struct.unpack_from('<I', frame, reads * 4)
        reads += 1
        return value

    def write(address, value):
        nonlocal writes
        page, within = divmod(writes * 4, PAGE)
        offset = page * 2 * PAGE + within
        assert page < 16 and address == STAGE + offset
        struct.pack_into('<I', staged, offset, value)
        writes += 1

    cpu.mmio, cpu.mmio_write = read, write
    cpu.run(entry, 1_000_000)
    assert cpu.ip == cpu.hook_base and reads == SIZE // 4
    if mode != 'hash_only':
        assert writes == SIZE // 4
        for i in range(16):
            assert staged[2*i*PAGE:(2*i+1)*PAGE] == frame[i*PAGE:(i+1)*PAGE]
            assert staged[(2*i+1)*PAGE:(2*i+2)*PAGE] == b'\xa5' * PAGE
    else:
        assert writes == 0
    if mode != 'copy_only':
        assert cpu.r[5] == fnv(frame)
    else:
        assert cpu.r[5] == 2166136261

    return cpu, reads, writes


def run(image, frame, slot, mode):
    code, mapping = program(image, mode)
    cpu, reads, writes = execute(code, frame, slot, mode)
    tally = Counter()
    for pc, at in mapping.items():
        group = ('multiply' if pc in MULTIPLY else 'other_hash' if pc in HASH
                 else 'stage_store' if pc == 0x7f4 else 'destination_setup' if pc in DEST
                 else 'frame_load' if pc == 0x7d4 else 'shared_setup_and_loop')
        tally[group] += cpu.cnt[at // 4]
    assert sum(tally.values()) == cpu.steps
    branches = sum(cpu.cnt[mapping[pc] // 4] for pc in BRANCH)
    # Sensitivity example using the project's previous card calibration. This does
    # not simulate queue overlap, multiply stalls or the bus timing of this loop.
    cycles = cpu.steps + branches + 34 * reads + 6 * writes
    return dict(guest_instructions=cpu.steps, word_reads=reads, word_writes=writes,
                conditional_branches=branches, instruction_counts=dict(sorted(tally.items())),
                modeled_ms_100mhz=dict(one_cycle_multiply=cycles / 100000,
                                      four_cycle_multiply=(cycles + 3 * tally['multiply']) / 100000))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frame', action='append', type=Path, default=[],
                        help='additional complete 65,536-byte presentation slot')
    args = parser.parse_args()
    image = (RELEASE / 'runner-page.bin').read_bytes()
    assert hashlib.sha256(image).hexdigest() == SHA256
    frames = [('zero', bytes(SIZE)), ('address-pattern', bytes(
        (i ^ (i >> 8) ^ (i >> 12)) & 255 for i in range(SIZE)))]
    frames.extend((f.name, f.read_bytes()) for f in args.frame)
    results, fixtures = {}, []
    for index, (name, frame) in enumerate(frames):
        if len(frame) != SIZE:
            parser.error(f'{name} must be exactly {SIZE} bytes')
        slot = index % 2
        fixtures.append(dict(name=name, slot=slot, sha256=hashlib.sha256(frame).hexdigest(),
                             fnv1a=f'{fnv(frame):08x}'))
        for mode in ('combined', 'copy_only', 'hash_only'):
            measured = run(image, frame, slot, mode)
            assert results.setdefault(mode, measured) == measured
    print(json.dumps(dict(runner_sha256=SHA256, fixtures=fixtures, modes=results), indent=2))


if __name__ == '__main__':
    main()
