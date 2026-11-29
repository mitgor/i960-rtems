#!/usr/bin/env python3
"""Replay a reviewed 1 MiB candidate through the abstract S3 command model."""
import argparse
import hashlib
import json
from pathlib import Path

from s3_model import BLOCK, READY, SIZE, S3Flash


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    base, target = args.base.read_bytes(), args.target.read_bytes()
    if len(base) != SIZE or len(target) != SIZE:
        raise ValueError("both images must be exactly 1 MiB")
    if base[:0x40000] != target[:0x40000] or base[0xC0000:] != target[0xC0000:]:
        raise ValueError("protected reset, x86 ROM, or descriptor region changed")
    chip = S3Flash(base)
    chip.vpp_enabled = True  # abstract allow flag; no physical voltage claim
    changed = []
    programs = 0
    for offset in range(0x40000, 0xC0000, BLOCK):
        if base[offset:offset + BLOCK] == target[offset:offset + BLOCK]:
            continue
        changed.append(f"0x{offset:05x}")
        chip.write(offset, 0x20)
        chip.write(offset, 0xD0)
        chip.tick()
        if chip.read(offset) != READY:
            raise AssertionError("modeled block erase status failed")
        for address in range(offset, offset + BLOCK):
            desired = target[address]
            if desired != 0xFF:
                chip.write(address, 0x40)
                chip.write(address, desired)
                chip.tick()
                if chip.read(address) != READY:
                    raise AssertionError(f"modeled program status failed at {address:#x}")
                programs += 1
        chip.write(offset, 0xFF)
        if chip.array[offset:offset + BLOCK] != target[offset:offset + BLOCK]:
            raise AssertionError(f"full modeled block readback failed at {offset:#x}")
    if chip.array != target:
        raise AssertionError("modeled full-array readback failed")
    receipt = {"gate": "28f008s3-command-model-replay", "result": "PASS",
        "base_sha256": digest(base), "target_sha256": digest(target),
        "changed_64k_blocks": changed, "program_commands": programs,
        "full_array_equal": True, "physical_card_tested": False,
        "flash_programmed": False, "voltage_or_timing_qualified": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(args.output)


if __name__ == "__main__":
    main()
