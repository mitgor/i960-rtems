#!/usr/bin/env python3
"""Run the linked switch_irq_leave function for all four owners in the flat interpreter.

Input: flat.bin and flat.sym from the kernel relink described in WALL-GUARD.md.
"""
import json
import struct
import sys
from pathlib import Path

from i960fast import CPU


def check_kernel(directory):
    image = (directory / 'flat.bin').read_bytes()
    symbols = {row[2]: int(row[0], 16)
               for line in (directory / 'flat.sym').read_text().splitlines()
               if len(row := line.split()) == 3}
    base = symbols['_start']
    cpu = CPU(8 << 20, base, len(image))
    cpu.mem[base:base + len(image)] = image
    cpu.trace_controls = 1 << 24
    steps = []
    cases = 0
    for owner in range(4):
        area = symbols['_switch_irq_areas'] + 8192 * owner
        frame = area + 3072
        # GCC i960 pads this 10-word record to a 16-byte array stride.
        life = symbols['_life'] + owner * 48
        thread = 0x2120 + owner * 16
        cpu.wr32(symbols['__Thread_Executing'], thread)
        for bad in [None, *range(64), *range(8128, 8192), 64, 8127, 'tc', 'owner']:
            cpu.mem[area:area + 8192] = bytes([0xa5]) * 8192
            cpu.wr32(area + 128, 0 if bad == 'tc' else cpu.trace_controls)
            if isinstance(bad, int):
                cpu.mem[area + bad] ^= 1
            struct.pack_into('<3I', cpu.mem, frame - 16, 3, 4, 5)
            struct.pack_into('<10I', cpu.mem, life, thread + (bad == 'owner'),
                             frame - 32, frame + 64, frame, 3, 4, 5, 1, 1, 0)
            cpu.wr32(symbols['_switch_fault'], 0x80)
            cpu.r = [0] * 36
            cpu.r[1] = area + 1024
            cpu.r[31] = cpu.r[1] - 64
            cpu.r[16:18] = owner, frame
            before = cpu.steps
            cpu.run(symbols['_switch_irq_leave'], 4000)
            expected = 4 if bad == 'owner' else 32 if bad == 'tc' else 0
            if isinstance(bad, int) and (bad < 64 or bad >= 8128):
                expected |= 16
            assert cpu.rd32(symbols['_switch_fault']) == (0x80 | expected), (owner, bad)
            assert cpu.rd32(life + 28) == int(bad == 'owner')
            assert cpu.rd32(life + 36) == int(bad != 'owner')
            if bad is None:
                steps.append(cpu.steps - before)
            cases += 1
    return dict(cases=cases, intact_irq_leave_instructions=steps)


if __name__ == '__main__':
    print(json.dumps(check_kernel(Path(sys.argv[1]))))
