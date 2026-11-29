#!/usr/bin/env python3
"""Build the one-page, read-only cache-map snapshot payload."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "rtems/accele160/ram_loader"))
from manifest import describe  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--toolchain-bin", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.out.exists():
        raise FileExistsError(a.out)
    a.out.mkdir(parents=True)
    src = Path(__file__).resolve().parent
    tool = a.toolchain_bin.resolve()
    def run(*words):
        subprocess.run([str(x) for x in words], check=True)
    for name, suffix in (("cache_probe", ".c"),
                         ("cache_probe_entry", ".S")):
        run(tool / "i960-coff-gcc", "-mrp", "-Os", "-fno-builtin",
            "-ffreestanding", "-c", src / (name + suffix),
            "-o", a.out / (name + ".o"))
    run(tool / "i960-elf-ld", "-T", src / "cache_probe.ld",
        "-o", a.out / "cache_probe.elf", a.out / "cache_probe_entry.o",
        a.out / "cache_probe.o")
    run(tool / "i960-elf-objcopy", "-O", "binary",
        a.out / "cache_probe.elf", a.out / "cache_probe.bin")
    rows = subprocess.check_output([str(tool / "i960-elf-nm"), "-n",
                                   str(a.out / "cache_probe.elf")], text=True)
    entries = [row.split()[0] for row in rows.splitlines()
               if row.split() and row.split()[-1] == "_ram_payload_entry"]
    if entries != ["c0710000"]:
        raise ValueError("RAM1 cache-probe entry changed")
    image = (a.out / "cache_probe.bin").read_bytes()
    if not 0 < len(image) <= 4096:
        raise ValueError("cache probe exceeds one page")
    image = image.ljust(4096, b"\x00")
    (a.out / "cache_probe_page.bin").write_bytes(image)
    (a.out / "cache_probe_manifest.json").write_text(
        json.dumps(describe(image, 0), indent=2) + "\n")
    print(json.dumps({"payload_bytes": len(image), "flash_writes": 0}, indent=2))


if __name__ == "__main__":
    main()
