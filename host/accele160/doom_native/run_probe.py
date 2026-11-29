#!/usr/bin/env python3
"""Qualify a persistent APP1 RAM payload; no flash operation."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import secrets
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "host/accele160/flash"))
sys.path.insert(0, str(ROOT / "rtems/transport"))
sys.path.insert(0, str(ROOT / "rtems/accele160/ram_loader"))
from run_ram_payload import Ram1, TARGET, PEER, DEVICE  # noqa: E402
from card_select import select, require_unbound_or_absent  # noqa: E402
from manifest import describe  # noqa: E402
from app1 import App1, PING, PING_XOR, RETURN_OK, WAD_PROBE  # noqa: E402
from wad1 import Wad1, DOOM2_BYTES, DOOM2_SHA256, PAGE  # noqa: E402
from manifest import fnv32  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--wad", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.receipt.exists():
        raise FileExistsError(args.receipt)
    image = args.image.read_bytes()
    manifest = json.loads(args.manifest.read_text())
    if manifest != describe(image, manifest["entry_offset"]):
        raise ValueError("RAM1 image and manifest differ")
    receipt = {"mode": "offline-review", "image_sha256": manifest["sha256"],
               "wad_sha256": DOOM2_SHA256, "flash_writes": 0}
    with Wad1(None, args.wad, 1):
        pass  # Verify the exact IWAD before admitting any live operation.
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
                epoch = secrets.randbelow(0xFFFFFFFF) + 1
                app = App1(link, epoch)
                app.prepare()
                run_seq = link.start_run()
                app.wait_ready()
                stack_sp = app.word(11)
                challenge = secrets.randbits(32)
                reply = app.command(PING, challenge)
                if reply != challenge ^ PING_XOR:
                    raise RuntimeError("APP1 PING reply mismatch")
                with Wad1(link, args.wad, epoch) as wad:
                    wad_reply = app.command(WAD_PROBE, DOOM2_BYTES,
                                            timeout=30, service=wad.poll)
                    expected = fnv32(os.pread(wad.fd, PAGE, 0))
                    if wad_reply != expected or wad.reads != [{
                            "sequence": 1, "offset": 0, "length": PAGE,
                            "fnv32": f"0x{expected:08x}"}]:
                        raise RuntimeError("APP1 WAD probe result mismatch")
                if app.stop() != RETURN_OK:
                    raise RuntimeError("APP1 STOP return mismatch")
                receipt.update(mode="live-app1", epoch=f"0x{epoch:08x}",
                               run_sequence=run_seq, challenge=f"0x{challenge:08x}",
                               private_stack_sp=f"0x{stack_sp:08x}",
                               reply=f"0x{reply:08x}", wad_first_page_fnv=f"0x{expected:08x}",
                               wad_reads=wad.reads, stop_return=f"0x{RETURN_OK:08x}",
                               boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                               card=card)
    args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    print(args.receipt)


if __name__ == "__main__":
    main()
