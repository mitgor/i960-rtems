#!/usr/bin/env python3
"""Run one Doom 2 frame from RAM on the native RTEMS card; never flash."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import secrets
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "host/accele160/flash"))
sys.path.insert(0, str(ROOT / "rtems/transport"))
sys.path.insert(0, str(ROOT / "rtems/accele160/ram_loader"))
from run_ram_payload import Ram1, TARGET, PEER, DEVICE, CONTROL  # noqa: E402
from card_select import select, require_unbound_or_absent  # noqa: E402
from manifest import describe, fnv32  # noqa: E402
from wad1 import Wad1, DOOM2_SHA256  # noqa: E402

BASE = 192
MAGIC = 0x31474E45
VERSION = 1
FRAME = 3
FINISHED = 4
FAULT = 5
STOP = 0x504F5453
RUN_OK = 0x9601B001
STAGE_ADDRESS = 0xC07D1000


class StopOnFailure:
    def __init__(self, link):
        self.link = link

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            try:
                write(self.link, 5, STOP)
            except Exception:
                pass  # Preserve the first failure; RAM1 outcome remains uncertain.


def word(link, offset):
    link.map_page(CONTROL)
    return link.word(BASE + offset)


def write(link, offset, value):
    link.map_page(CONTROL)
    link.write_word(BASE + offset, value)


def read_stage(link, address):
    if address != STAGE_ADDRESS:
        raise ValueError("unadmitted frame stage address")
    result = bytearray()
    for index in range(16):
        link.map_page(address - 4096 + index * 8192)
        result.extend(link.bar[4096:8192])
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--wad", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    image = args.image.read_bytes()
    manifest = json.loads(args.manifest.read_text())
    if manifest != describe(image, manifest["entry_offset"]):
        raise ValueError("RAM1 image/manifest mismatch")
    receipt = {"mode": "offline-review", "payload_sha256": manifest["sha256"],
               "wad_sha256": DOOM2_SHA256, "flash_writes": 0}
    with Wad1(None, args.wad, 1):
        pass
    if args.live:
        with open("/run/lock/i960-loadrun.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            card = select(TARGET, "accele160")
            peer = require_unbound_or_absent(PEER, "accele160")
            if card["driver"] is not None or peer["present"]:
                raise RuntimeError("single unbound Slot 5 card required")
            if list(DEVICE.glob("host*/target*/*/block/*")):
                raise RuntimeError("card exposes storage")
            with Ram1() as link:
                link.upload(image, manifest, run=False)
                epoch = secrets.randbelow(0xffffffff) + 1
                link.map_page(CONTROL)
                for index in range(16):
                    link.write_word(BASE + index, 0)
                for index in range(11):
                    link.write_word(160 + index, 0)
                write(link, 2, epoch)
                run_sequence = link.start_run()
                start = time.monotonic()
                frame = None
                with StopOnFailure(link), Wad1(link, args.wad, epoch) as wad:
                    while time.monotonic() - start < 120:
                        elapsed = int((time.monotonic() - start) * 1000)
                        write(link, 4, elapsed & 0xffffffff)
                        wad.poll()
                        state = word(link, 3)
                        if state == FAULT:
                            raise RuntimeError(f"ENG1 fault {word(link, 12):08x}")
                        if word(link, 6) == 1 and frame is None:
                            state = word(link, 3)  # re-read after frame publish
                            if word(link, 0) != MAGIC or word(link, 1) != VERSION or (
                                    word(link, 2) != epoch or state != FRAME):
                                raise RuntimeError("ENG1 frame identity mismatch")
                            address, expected = word(link, 8), word(link, 9)
                            if address != STAGE_ADDRESS:
                                raise RuntimeError(f"unadmitted frame address {address:08x}")
                            frame = read_stage(link, address)
                            if word(link, 6) != 1 or word(link, 7) != 0 or (
                                    fnv32(frame) != expected):
                                raise RuntimeError("frame changed or failed FNV")
                            write(link, 7, 1)  # exact frame ACK after checked read
                        if frame is not None:
                            returned = link.poll_run_return()
                            if returned is not None:
                                if returned != RUN_OK or word(link, 3) != FINISHED:
                                    raise RuntimeError(f"Doom runner returned {returned:08x}")
                                result = struct.pack("<12I", *(link.word(208 + i)
                                                                  for i in range(12)))
                                receipt.update(mode="live-one-frame", card=card,
                                               boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                                               epoch=f"0x{epoch:08x}", run_sequence=run_sequence,
                                               private_stack_sp=f"0x{word(link, 13):08x}",
                                               engine_file_fnv=f"0x{word(link, 14):08x}",
                                               engine_return=f"0x{word(link, 10):08x}",
                                               engine_result=list(struct.unpack("<12I", result)),
                                               wad_reads=word(link, 11),
                                               frame_address=f"0x{address:08x}",
                                               frame_fnv=f"0x{expected:08x}",
                                               frame_sha256=hashlib.sha256(frame).hexdigest(),
                                               return_word=f"0x{returned:08x}")
                                break
                        time.sleep(0.001)
                    else:
                        write(link, 5, STOP)
                        raise TimeoutError("ENG1 did not complete within 120 seconds")
                if frame is None:
                    raise RuntimeError("Doom runner returned without frame")
        args.out.mkdir(parents=True)
        (args.out / "frame.bin").write_bytes(frame)
    else:
        args.out.mkdir(parents=True)
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
