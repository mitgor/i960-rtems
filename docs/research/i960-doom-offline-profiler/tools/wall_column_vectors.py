#!/usr/bin/env python3
"""Execute linked _doom_column_reg on edge cases. Takes 10000.bin and its symbol address."""
import itertools
import sys
from pathlib import Path

from i960fast import CPU


def check(binary, entry):
    code = binary.read_bytes()
    cpu = CPU(2 << 20, 0x10000, len(code))
    cpu.mem[0x10000:0x10000 + len(code)] = code
    texture, palette, screen = 0x120000, 0x121000, 0x130000
    source = bytes((i * 37 + 9) % 256 for i in range(128))
    colours = bytes((i * 13 + 1) % 256 for i in range(256))
    cpu.mem[texture:texture + len(source)] = source
    cpu.mem[palette:palette + len(colours)] = colours
    pristine = bytes([0xcc]) * (320 * 201)
    cases = 0
    for n, length, phase, step, mode in itertools.product(
            (0, 1, 2, 3, 16, 199, 200), (0, 7), (0, 0x7fffff, 0xffff0000),
            (0, 0x10000, 0x18237, 0xffff8000), ('pair', 'odd', 'single', 'apart')):
        dest = screen + 2 + (mode == 'odd')
        other = 0 if mode == 'single' else dest + (5 if mode == 'apart' else 1)
        expected = bytearray(pristine)
        for row in range(n):
            pos = (phase + row * step) & 0xffffffff
            signed = pos if pos < 0x80000000 else pos - 0x100000000
            index = min(max(signed >> 16, 0), length - 1) if length else (pos >> 16) & 127
            value = colours[source[index]]
            expected[dest - screen + 320 * row] = value
            if other:
                expected[other - screen + 320 * row] = value
        cpu.mem[screen:screen + len(pristine)] = pristine
        cpu.r = [0] * 36
        cpu.r[1] = 0x170000
        cpu.r[31] = cpu.r[1] - 64
        cpu.r[16:24] = dest, other, texture, palette, phase, step, n, length
        cpu.run(entry, 50000)
        assert cpu.mem[screen:screen + len(pristine)] == expected, (n, length, phase, step, mode)
        cases += 1
    return cases


if __name__ == '__main__':
    print(check(Path(sys.argv[1]), int(sys.argv[2], 16)), 'wall-column cases passed')
