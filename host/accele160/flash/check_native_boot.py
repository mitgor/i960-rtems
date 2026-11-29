#!/usr/bin/env python3
"""Review separately captured native PCI0/status BAR reads without touching hardware."""
import argparse
import json
from pathlib import Path
import struct


def load_trace(path, offset, size):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if len(rows) != 46:
        raise ValueError(f"{path}: expected 46 one-second PCI samples")
    first = rows[0]
    data = bytes.fromhex(first["bar_bytes"])
    if (first["bar_offset"] != offset or len(data) != size or
            any(row["boot_id"] != first["boot_id"] or
                row["bar_offset"] != offset or row["bar_bytes"] != first["bar_bytes"] or
                row["config_before"][:12] != "691050000601" or
                row["config_now"][:12] != "691050000601"
                for row in rows)):
        raise ValueError(f"{path}: card identity, BAR bytes, or PCI response changed")
    if rows[-1]["elapsed_s"] < 40:
        raise ValueError(f"{path}: post-read observation too short")
    return first["boot_id"], data, rows[-1]["elapsed_s"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pci0-trace", type=Path, required=True)
    parser.add_argument("--status-trace", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    boot0, pci0_data, post0 = load_trace(args.pci0_trace, 0x1ee0, 32)
    boot1, status_data, post1 = load_trace(args.status_trace, 0x1f00, 64)
    if boot0 != boot1:
        raise ValueError("reports came from different boots")
    pci0 = struct.unpack("<8I", pci0_data)
    status = struct.unpack("<16I", status_data)
    checks = {
        "pci_release_marker": pci0[0] == 0x30494350,
        "pci_retry_released": (pci0[2] & 0xff) == 0x48 and not (pci0[2] & 4),
        "option_rom_hidden": pci0[3] == 3,
        "card_identity": pci0[4:6] == (0x00501069, 0x00541069),
        "rtems_stage_two": status[:2] == (0x32544753, 0x2000),
        "rtems_pass": status[7] == 0x50415353,
    }
    result = {
        "boot_id": boot0,
        "pci0_words": [f"{x:08x}" for x in pci0],
        "status_words": [f"{x:08x}" for x in status],
        "post_read_pci_observation_seconds": [post0, post1],
        "checks": checks, "passed": all(checks.values()),
        "persistent_flash_full_readback": False,
        "hardware_accessed_by_this_review": False,
    }
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(args.out)
    if not result["passed"]:
        raise RuntimeError("native report check failed")


if __name__ == "__main__":
    main()
