#!/usr/bin/env python3
"""Rebase the pinned optimized i960 Doom template for native RAM staging."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

ENGINE_BASE = 0xC0600000
RAM1_BASE = 0xC0710000
CACHED_ENGINE_BASE = 0xC0810000
CACHED_ARENA_BASE = 0xC08E0000
MAX_SPAN = 0x100000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rebase(template, sites_bytes, manifest, destination=ENGINE_BASE):
    if (manifest.get("card_profile") != "accele160" or
            not manifest.get("persistent_play") or not manifest.get("pingpong") or
            not manifest.get("linker_match") or
            manifest.get("template_sha256") != sha(template) or
            manifest.get("metadata_sha256") != sha(sites_bytes)):
        raise ValueError("optimized engine identity or mode mismatch")
    span = manifest.get("memory_bytes")
    entry = manifest.get("entry")
    if (not isinstance(span, int) or not 0 < span <= MAX_SPAN or
            not isinstance(entry, int) or not 0 <= entry < len(template) or
            len(template) != manifest.get("file_bytes") or
            destination not in (ENGINE_BASE, CACHED_ENGINE_BASE) or
            destination % 16 or
            destination + span >= (RAM1_BASE if destination == ENGINE_BASE
                                  else CACHED_ARENA_BASE)):
        raise ValueError("engine geometry collides with reserved memory")
    sites = manifest.get("relocations")
    if (not isinstance(sites, list) or not sites or
            len(sites_bytes) != 4 * len(sites) or
            list(struct.unpack(f"<{len(sites)}I", sites_bytes)) != sites or
            sites != sorted(set(sites))):
        raise ValueError("relocation metadata mismatch")
    image = bytearray(template)
    for offset in sites:
        if offset % 4 or offset > len(image) - 4:
            raise ValueError("relocation site outside engine file")
        relative = struct.unpack_from("<I", image, offset)[0]
        if relative > span:
            raise ValueError("relocation target outside engine span")
        struct.pack_into("<I", image, offset, destination + relative)
    result = {
        "format": "accele160-native-ram-engine-v1",
        "source_template_sha256": sha(template),
        "source_relocations_sha256": sha(sites_bytes),
        "destination": f"0x{destination:08x}",
        "entry_address": f"0x{destination + entry:08x}",
        "file_bytes": len(image),
        "memory_bytes": span,
        "relocation_count": len(sites),
        "relocated_sha256": sha(image),
        "source_wad_profile": "doom2" if manifest.get("doom2") else "freedoom1",
        "flash_writes": 0,
    }
    return bytes(image), result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--relocations", type=Path, required=True)
    parser.add_argument("--engine-manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--destination", type=lambda value: int(value, 0),
                        default=ENGINE_BASE, choices=(ENGINE_BASE, CACHED_ENGINE_BASE))
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    image, record = rebase(args.template.read_bytes(),
                           args.relocations.read_bytes(),
                           json.loads(args.engine_manifest.read_text()),
                           destination=args.destination)
    args.out.mkdir(parents=True)
    (args.out / "engine-relocated.bin").write_bytes(image)
    (args.out / "engine-relocated.json").write_text(json.dumps(record, indent=2) + "\n")
    print(args.out)


if __name__ == "__main__":
    main()
