#!/usr/bin/env python3
"""Cross-build a RAM1 engine-copy proof; it never executes the engine."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "rtems/accele160/ram_loader"))
from manifest import describe, fnv32  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--engine-record", type=Path, required=True)
    parser.add_argument("--toolchain-bin", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    engine = args.engine.resolve()
    record = json.loads(args.engine_record.read_text())
    blob = engine.read_bytes()
    if (len(blob) != record.get("file_bytes") or
            hashlib.sha256(blob).hexdigest() != record.get("relocated_sha256") or
            record.get("destination") != "0xc0600000" or
            not 0 < record.get("memory_bytes", 0) <= 0x100000):
        raise ValueError("relocated engine identity/geometry mismatch")
    args.out.mkdir(parents=True)
    tool = args.toolchain_bin.resolve()
    src = Path(__file__).resolve().parent
    (args.out / "engine_stage_identity.h").write_text(
        f"#define ENGINE_FILE_BYTES {len(blob)}u\n"
        f"#define ENGINE_SPAN_BYTES {record['memory_bytes']}u\n"
        f"#define ENGINE_FILE_FNV 0x{fnv32(blob):08x}u\n")
    # The build directory and engine path are controlled local paths. Reject
    # assembler quoting characters before creating an .incbin directive.
    if '"' in str(engine) or "\n" in str(engine):
        raise ValueError("engine path cannot be quoted in assembler")
    (args.out / "engine_blob.S").write_text(
        '.section .rodata,"a"\n.globl _engine_blob_start\n_engine_blob_start:\n'
        f'.incbin "{engine}"\n.globl _engine_blob_end\n_engine_blob_end:\n')
    def run(*words):
        subprocess.run([str(x) for x in words], check=True)
    for name in ("stage", "stage_entry", "engine_blob"):
        source = src / (name + (".c" if name == "stage" else ".S"))
        if name == "engine_blob":
            source = args.out / "engine_blob.S"
        run(tool / "i960-coff-gcc", "-mrp", "-Os", "-fno-builtin",
            "-ffreestanding", "-I", args.out, "-c", source,
            "-o", args.out / (name + ".o"))
    run(tool / "i960-elf-ld", "-T", src / "stage.ld", "-Map",
        args.out / "stage.map", "-o", args.out / "stage.elf",
        *(args.out / (name + ".o") for name in ("stage_entry", "stage", "engine_blob")))
    run(tool / "i960-elf-objcopy", "-O", "binary", args.out / "stage.elf",
        args.out / "stage.bin")
    symbols = subprocess.check_output([str(tool / "i960-elf-nm"), "-n",
                                       str(args.out / "stage.elf")], text=True)
    (args.out / "stage.symbols").write_text(symbols)
    entries = [row.split() for row in symbols.splitlines()
               if row.split() and row.split()[-1] == "_ram_payload_entry"]
    if len(entries) != 1 or int(entries[0][0], 16) != 0xC0710000:
        raise ValueError("stage entry is not at RAM1 base")
    image = (args.out / "stage.bin").read_bytes()
    if not image or len(image) > 0xE0000:
        raise ValueError("stage image exceeds RAM1 limit")
    image = image.ljust((len(image) + 4095) & ~4095, b"\x00")
    (args.out / "stage-page.bin").write_bytes(image)
    (args.out / "stage-manifest.json").write_text(
        json.dumps(describe(image, 0), indent=2) + "\n")
    print(json.dumps({"payload_bytes": len(image), "engine_file_bytes": len(blob),
                      "engine_span_bytes": record["memory_bytes"],
                      "payload_sha256": hashlib.sha256(image).hexdigest(),
                      "flash_writes": 0}, indent=2))


if __name__ == "__main__":
    main()
