#!/usr/bin/env python3
"""Pin stock 6.00-05 flash commands and board gate from two full dumps."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "host/accele160/readimage"))
from verify_full_dump import unpack  # noqa: E402

BASE = 0xC0010000
EXPECTED_FLASH = {
    "0a951782a7ccd1855746ffeb3a1b64563287bc56e0dce77d63b79c71ec3b502a",
    "0ca0f4b6dd08d2f71102c6dbb174dfd1b151bce53f943bc571f66a85c9d6e943",
}
EXPECTED_RUNTIME = "09e84895223627edeff8f1a6902d2a9a573c2c3e7769a5ea16caaa32cf07e3db"

# Exact i960 instruction bytes from the accepted stock runtime. The offsets
# below are runtime addresses, not offsets into the compressed flash image.
ANCHORS = {
    "erase_setup_20": (0xC0055258, "00109182"),
    "erase_confirm_d0": (0xC0055268, "00109182"),
    "status_poll_70": (0xC0055300, "04dea1590010a48200108480"),
    "clear_status_50": (0xC0055330, "5000a08c0010a482"),
    "program_setup_40": (0xC0055390, "861950580616285c00505182"),
    "program_data_byte": (0xC00553A4, "0050a182"),
    "gate_set_bit3": (0xC0055424, "8309a558"),
    "gate_write_enable": (0xC0055450, "0030a082000050e0"),
    "gate_clear_bit3": (0xC0055490, "030ea558"),
    "gate_second_set": (0xC00554C8, "8309a558"),
    "gate_second_clear": (0xC0055524, "030ea558"),
    "gate_write_disable": (0xC005553C, "0030a082000050e0"),
}


def audit(flash: bytes) -> dict:
    digest = hashlib.sha256(flash).hexdigest()
    if len(flash) != 0x100000 or digest not in EXPECTED_FLASH:
        raise ValueError("not one of the two pinned AcceleRAID stock images")
    runtime, _ = unpack(flash[0x47000:0xc0000])
    runtime_digest = hashlib.sha256(runtime).hexdigest()
    if runtime_digest != EXPECTED_RUNTIME:
        raise ValueError("stock runtime differs")
    for name, (address, hex_bytes) in ANCHORS.items():
        expected = bytes.fromhex(hex_bytes)
        if runtime[address - BASE:address - BASE + len(expected)] != expected:
            raise ValueError(f"stock writer anchor {name} differs")
    return {"flash_sha256": digest, "runtime_sha256": runtime_digest,
            "anchors": {name: f"0x{address:08x}"
                        for name, (address, _) in ANCHORS.items()},
            "board_control_address": "0xe0500000",
            "board_control_program_bit": 3,
            "physical_voltage_measured": False}


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: audit_stock_writer.py STOCK_IMAGE OUTPUT_JSON")
    source, destination = Path(sys.argv[1]), Path(sys.argv[2])
    if destination.exists():
        raise FileExistsError(destination)
    result = audit(source.read_bytes())
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(destination)


if __name__ == "__main__":
    main()
