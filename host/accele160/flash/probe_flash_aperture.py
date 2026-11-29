#!/usr/bin/env python3
"""Read 16 flash bytes through the 80303 inbound aperture; restore PIATVR."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "rtems/transport"))
from card_select import select, require_unbound_or_absent

BOOT = "d88ce117-c44b-434a-ada3-20e1823cbc54"
TARGET = "0000:37:09.1"
PEER = "0000:37:04.1"
CANDIDATE = Path("/home/mit/i960-pci-release-20261119/native-passive-pci-release-slot5-10112502260.bin")
CANDIDATE_SHA = "4cdfbf29ea7fddb8b667bc3eddd7efa43e95d160df4fcbd51070a974c00edc5b"


def pci_read(reg):
    return subprocess.check_output(["setpci", "-s", "37:09.1", reg], text=True).strip()


def pci_write(reg, value):
    subprocess.run(["setpci", "-s", "37:09.1", reg + "=" + value], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flash-offset", type=lambda value: int(value, 0),
                        choices=(0x40000, 0x41000), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    piatvr_target = f"{0xfef00000 + args.flash_offset - 0x1000:08x}"
    lock = open("/run/lock/i960-loadrun.lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if args.out.exists():
        raise FileExistsError(args.out)
    if Path("/proc/sys/kernel/random/boot_id").read_text().strip() != BOOT:
        raise RuntimeError("unexpected boot")
    card = select(TARGET, "accele160")
    peer = require_unbound_or_absent(PEER, "accele160")
    if card["driver"] is not None or peer["present"]:
        raise RuntimeError("single unbound target required")
    image = CANDIDATE.read_bytes()
    if len(image) != 0x100000 or hashlib.sha256(image).hexdigest() != CANDIDATE_SHA:
        raise RuntimeError("candidate image changed")
    original = pci_read("44.l")
    if original != "c0000000" or pci_read("00.w") != "1069":
        raise RuntimeError("unexpected PCI aperture baseline")
    data = None
    try:
        pci_write("44.l", piatvr_target)
        if pci_read("44.l") != piatvr_target:
            raise RuntimeError("PIATVR did not select the flash page")
        child = subprocess.run([sys.executable, "-c",
            "import mmap,os;fd=os.open('/sys/bus/pci/devices/0000:37:09.1/resource0',os.O_RDONLY|os.O_SYNC);m=mmap.mmap(fd,8192,access=mmap.ACCESS_READ);print(bytes(m[0x1000:0x1010]).hex());m.close();os.close(fd)"],
            check=True, capture_output=True, text=True, timeout=5)
        data = bytes.fromhex(child.stdout.strip())
    finally:
        pci_write("44.l", original)
    restored = pci_read("44.l") == original
    result = {
        "boot_id": BOOT, "card": card, "peer": peer,
        "candidate_sha256": CANDIDATE_SHA,
        "flash_offset": args.flash_offset, "piatvr_selected": piatvr_target,
        "expected_hex": image[args.flash_offset:args.flash_offset + 16].hex(),
        "read_hex": data.hex() if data is not None else None,
        "piatvr_restored": restored,
        "target_vendor_after": pci_read("00.w"),
        "no_flash_write_issued": True,
    }
    result["passed"] = (restored and result["target_vendor_after"] == "1069" and
                        result["read_hex"] == result["expected_hex"])
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(args.out)
    if not result["passed"]:
        raise RuntimeError("flash aperture probe failed; inspect saved receipt")


if __name__ == "__main__":
    main()
