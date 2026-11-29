#!/usr/bin/env python3
"""Read a bounded BAR slice, then observe PCI identity without further BAR access."""
import argparse
import json
import mmap
import os
from pathlib import Path
import time

DEVICE = Path("/sys/bus/pci/devices/0000:37:09.1")


def pci_identity():
    fd = os.open(DEVICE / "config", os.O_RDONLY)
    try:
        data = os.pread(fd, 8, 0)
    finally:
        os.close(fd)
    return data.hex()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offset", type=lambda value: int(value, 0),
                        choices=(0x1ee0, 0x1f00), required=True)
    parser.add_argument("--bytes", type=int, choices=(4, 32, 64), default=4)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--boot-id", required=True)
    args = parser.parse_args()
    if args.offset == 0x1ee0 and args.bytes > 32:
        raise ValueError("PCI0 is only 32 bytes")
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if boot != args.boot_id:
        raise RuntimeError("unexpected boot")
    if args.out.exists():
        raise FileExistsError(args.out)
    before = pci_identity()
    if before[:8] != "69105000":
        raise RuntimeError(f"target identity not live: {before}")
    fd = os.open(DEVICE / "resource0", os.O_RDONLY | os.O_SYNC)
    try:
        mmio = mmap.mmap(fd, 0x2000, access=mmap.ACCESS_READ)
        try:
            data = bytes(mmio[args.offset:args.offset + args.bytes])
        finally:
            mmio.close()
    finally:
        os.close(fd)
    with args.out.open("x") as log:
        start = time.monotonic()
        for index in range(46):
            row = {
                "boot_id": boot, "sample": index,
                "elapsed_s": round(time.monotonic() - start, 3),
                "uptime_s": float(Path("/proc/uptime").read_text().split()[0]),
                "bar_offset": args.offset, "bar_bytes": data.hex(),
                "config_before": before,
                "config_now": pci_identity(),
            }
            log.write(json.dumps(row) + "\n")
            log.flush()
            delay = start + index + 1 - time.monotonic()
            if delay > 0 and index < 45:
                time.sleep(delay)
    print(args.out)


if __name__ == "__main__":
    main()
