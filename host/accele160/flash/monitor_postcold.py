#!/usr/bin/env python3
"""Sample Slot 5 PCI configuration after cold boot; never bind or write the card."""
import argparse
import json
import os
from pathlib import Path
import time

TARGET = Path("/sys/bus/pci/devices/0000:37:09.1/config")
BRIDGE = Path("/sys/bus/pci/devices/0000:37:09.0/config")


def config(path, size):
    try:
        fd = os.open(path, os.O_RDONLY)
        try:
            return os.pread(fd, size, 0)
        finally:
            os.close(fd)
    except OSError as error:
        return {"error": str(error)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=180)
    args = parser.parse_args()
    if args.seconds < 1 or args.seconds > 600:
        raise ValueError("bounded duration required")
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    output = args.out_dir / (boot + ".jsonl")
    with output.open("x") as log:
        start = time.monotonic()
        for index in range(args.seconds + 1):
            target = config(TARGET, 8)
            bridge = config(BRIDGE, 0x42)
            row = {
                "boot_id": boot,
                "sample": index,
                "uptime_s": float(Path("/proc/uptime").read_text().split()[0]),
                "target_vendor": target[:2].hex() if isinstance(target, bytes) else target,
                "target_device": target[2:4].hex() if isinstance(target, bytes) else None,
                "target_command": target[4:6].hex() if isinstance(target, bytes) else None,
                "bridge_vendor": bridge[:2].hex() if isinstance(bridge, bytes) else bridge,
                "bridge_ebcr": bridge[0x40:0x42].hex() if isinstance(bridge, bytes) else None,
            }
            log.write(json.dumps(row) + "\n")
            log.flush()
            os.fsync(log.fileno())
            delay = start + index + 1 - time.monotonic()
            if delay > 0 and index < args.seconds:
                time.sleep(delay)
    print(output)


if __name__ == "__main__":
    main()
