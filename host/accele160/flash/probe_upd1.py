#!/usr/bin/env python3
"""Read UPD1 control words through a reversible BAR mapping; no BAR writes."""
import argparse
import json
import mmap
import os
from pathlib import Path
import struct
import time

DEVICE = Path("/sys/bus/pci/devices/0000:37:09.1")
PEER = Path("/sys/bus/pci/devices/0000:37:04.1")
DEFAULT_PIATVR = 0xC0000000
UPD1_PIATVR = 0xC0800000


def read32(fd, offset):
    return struct.unpack("<I", os.pread(fd, 4, offset))[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or PEER.exists() or not DEVICE.exists():
        raise RuntimeError("receipt exists, peer present, or target absent")
    if (DEVICE / "driver").exists():
        raise RuntimeError("target driver is bound")
    cfg = os.open(DEVICE / "config", os.O_RDWR)
    bar_fd = None
    bar = None
    original = None
    words = None
    try:
        if os.pread(cfg, 4, 0) != bytes.fromhex("69105000"):
            raise RuntimeError("PCI identity changed")
        original = read32(cfg, 0x44)
        if original != DEFAULT_PIATVR:
            raise RuntimeError(f"unexpected PIATVR 0x{original:08x}")
        bar_fd = os.open(DEVICE / "resource0", os.O_RDONLY | os.O_SYNC)
        bar = mmap.mmap(bar_fd, 0x2000, access=mmap.ACCESS_READ)
        if os.pwrite(cfg, struct.pack("<I", UPD1_PIATVR), 0x44) != 4:
            raise RuntimeError("short PIATVR write")
        if read32(cfg, 0x44) != UPD1_PIATVR:
            raise RuntimeError("PIATVR remap did not read back")
        words = struct.unpack("<11I", bar[0x1000:0x102c])
    finally:
        if original == DEFAULT_PIATVR:
            os.pwrite(cfg, struct.pack("<I", original), 0x44)
        if bar is not None:
            bar.close()
        if bar_fd is not None:
            os.close(bar_fd)
        restored = read32(cfg, 0x44)
        identity = os.pread(cfg, 8, 0).hex()
        os.close(cfg)
    if restored != DEFAULT_PIATVR or identity[:8] != "69105000":
        raise RuntimeError("PIATVR or PCI identity did not restore")
    if words is None:
        raise RuntimeError("UPD1 words not read")
    result = {
        "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        "uptime_s": float(Path("/proc/uptime").read_text().split()[0]),
        "control_words": [f"0x{word:08x}" for word in words],
        "magic_ok": words[0] == 0x31445055,
        "version_ok": words[10] == 2,
        "idle": words[1] == words[2] and words[8] == 0 and words[9] == 0,
        "piatvr_restored": True,
        "pci_identity_after": identity,
        "bar_writes": 0,
        "flash_writes": 0,
    }
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(args.out)
    if not all(result[key] for key in ("magic_ok", "version_ok", "idle")):
        raise RuntimeError("UPD1 control page not idle or not present")


if __name__ == "__main__":
    main()
