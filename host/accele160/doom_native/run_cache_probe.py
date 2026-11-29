#!/usr/bin/env python3
"""Snapshot native i960 cache-map registers through a read-only RAM1 payload."""
import argparse
import fcntl
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "host/accele160/flash"))
sys.path.insert(0, str(ROOT / "rtems/transport"))
sys.path.insert(0, str(ROOT / "rtems/accele160/ram_loader"))
from run_ram_payload import Ram1, TARGET, PEER, DEVICE, CONTROL  # noqa: E402
from card_select import select, require_unbound_or_absent  # noqa: E402
from manifest import describe  # noqa: E402

MAGIC = 0x314D4C43
RETURN = 0x9601C001


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--live", action="store_true")
    a = p.parse_args()
    if a.out.exists():
        raise FileExistsError(a.out)
    image = a.image.read_bytes()
    manifest = json.loads(a.manifest.read_text())
    if manifest != describe(image, manifest["entry_offset"]):
        raise ValueError("cache probe manifest mismatch")
    result = {"mode": "offline-review", "image_sha256": manifest["sha256"],
              "flash_writes": 0}
    if a.live:
        with open("/run/lock/i960-loadrun.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            card = select(TARGET, "accele160")
            peer = require_unbound_or_absent(PEER, "accele160")
            if card["driver"] is not None or peer["present"] or (
                    list(DEVICE.glob("host*/target*/*/block/*"))):
                raise RuntimeError("single unbound nonstorage Slot 5 card required")
            with Ram1() as link:
                link.map_page(CONTROL)
                for i in range(7):
                    link.write_word(80 + i, 0)
                run = link.upload(image, manifest, run=True)
                if run["return_word"] != f"0x{RETURN:08x}":
                    raise RuntimeError(f"cache probe returned {run['return_word']}")
                link.map_page(CONTROL)
                words = [link.word(80 + i) for i in range(7)]
                if words[0] != MAGIC:
                    raise RuntimeError("cache probe record absent")
                result.update(mode="live-read-only", card=card,
                              boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                              dlmcon=f"0x{words[1]:08x}",
                              lmadr0=f"0x{words[2]:08x}",
                              lmmr0=f"0x{words[3]:08x}",
                              lmadr1=f"0x{words[4]:08x}",
                              lmmr1=f"0x{words[5]:08x}",
                              dcache_status=f"0x{words[6]:08x}",
                              return_word=run["return_word"])
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
