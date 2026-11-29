#!/usr/bin/env python3
"""Describe a fixed-address RAM payload for the future RAM1 upload protocol."""
import argparse
import hashlib
import json
from pathlib import Path

LOAD_ADDRESS = 0xC0710000
MAX_BYTES = 0xE0000
CHUNK_BYTES = 4096


def fnv32(data: bytes) -> int:
    value = 2166136261
    for byte in data:
        value = ((value ^ byte) * 16777619) & 0xFFFFFFFF
    return value


def describe(image: bytes, entry_offset: int) -> dict:
    if (not image or len(image) > MAX_BYTES or len(image) % CHUNK_BYTES or
            entry_offset < 0 or entry_offset >= len(image) or entry_offset % 4):
        raise ValueError("invalid RAM image size or entry offset")
    return {
        "format": "accele160-ram1-v1",
        "load_address": f"0x{LOAD_ADDRESS:08x}",
        "entry_address": f"0x{LOAD_ADDRESS + entry_offset:08x}",
        "entry_offset": entry_offset,
        "image_bytes": len(image),
        "chunk_bytes": CHUNK_BYTES,
        "sha256": hashlib.sha256(image).hexdigest(),
        "chunks_fnv32": [f"0x{fnv32(image[i:i + CHUNK_BYTES]):08x}"
                         for i in range(0, len(image), CHUNK_BYTES)],
        "flash_writes": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--entry-offset", type=lambda value: int(value, 0),
                        required=True)
    args = parser.parse_args()
    if args.manifest.exists():
        raise FileExistsError(args.manifest)
    result = describe(args.image.read_bytes(), args.entry_offset)
    args.manifest.write_text(json.dumps(result, indent=2) + "\n")
    print(args.manifest)


if __name__ == "__main__":
    main()
