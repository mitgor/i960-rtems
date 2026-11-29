#!/usr/bin/env python3
"""Read RAM1 and lower Doom records after a stopped or failed one-shot run."""
import fcntl
import json
import mmap
import os
from pathlib import Path
import struct

DEVICE = Path("/sys/bus/pci/devices/0000:37:09.1")
DEFAULT = 0xC0000000


def main():
    with open("/run/lock/i960-loadrun.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config = os.open(DEVICE / "config", os.O_RDWR)
        resource = None
        bar = None
        try:
            if (os.pread(config, 4, 0) != bytes.fromhex("69105000") or
                    struct.unpack("<I", os.pread(config, 4, 0x44))[0] != DEFAULT):
                raise RuntimeError("PCI identity or PIATVR baseline changed")
            resource = os.open(DEVICE / "resource0", os.O_RDWR | os.O_SYNC)
            bar = mmap.mmap(resource, 8192, access=mmap.ACCESS_WRITE)
            result = {}
            for name, address, first, count in (
                    ("ram1", 0xC0804000, 0, 18),
                    ("app1", 0xC0704000, 128, 16),
                    ("wad1", 0xC0704000, 160, 11),
                    ("eng1", 0xC0704000, 192, 35),
                    ("wad_data", 0xC0706000, 0, 8)):
                os.pwrite(config, struct.pack("<I", address), 0x44)
                if struct.unpack("<I", os.pread(config, 4, 0x44))[0] != address:
                    raise RuntimeError("PIATVR readback failed")
                result[name] = [f"0x{struct.unpack_from('<I', bar, 4096 + 4*i)[0]:08x}"
                                for i in range(first, first + count)]
            print(json.dumps(result, indent=2))
        finally:
            os.pwrite(config, struct.pack("<I", DEFAULT), 0x44)
            if bar is not None:
                bar.close()
            if resource is not None:
                os.close(resource)
            restored = struct.unpack("<I", os.pread(config, 4, 0x44))[0]
            os.close(config)
            if restored != DEFAULT:
                raise RuntimeError("PIATVR restore failed")


if __name__ == "__main__":
    main()
