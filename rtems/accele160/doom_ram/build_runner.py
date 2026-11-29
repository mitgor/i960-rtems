#!/usr/bin/env python3
"""Build a bounded, RAM-only Doom 2 runner around an admitted engine image."""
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
    parser.add_argument("--engine-elf", type=Path, required=True)
    parser.add_argument("--toolchain-bin", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--continuous", action="store_true")
    parser.add_argument("--cache-upper", action="store_true",
                        help="temporary guarded upper-bank cache map with lower app exchange")
    parser.add_argument("--lower-app-pages", action="store_true",
                        help="uncached control run using the same lower app exchange pages")
    parser.add_argument("--engine-cached", action="store_true",
                        help="place relocated engine at c0810000 inside cached upper bank")
    parser.add_argument("--hoist-frame-fnv", action="store_true",
                        help="load frame FNV constants once before staging")
    parser.add_argument("--select-frame-fnv", action="store_true",
                        help="ENG1 v2 continuous runner with host-selected frame checks")
    args = parser.parse_args()
    if args.select_frame_fnv and not (args.continuous and args.cache_upper):
        parser.error("--select-frame-fnv requires --continuous and --cache-upper")
    if args.cache_upper and args.lower_app_pages:
        raise ValueError("choose cache-upper or lower-app-pages, not both")
    if args.engine_cached and not args.cache_upper:
        raise ValueError("cached engine requires guarded upper-bank cache map")
    if args.out.exists():
        raise FileExistsError(args.out)
    record = json.loads(args.engine_record.read_text())
    blob = args.engine.read_bytes()
    engine_base = 0xC0810000 if args.engine_cached else 0xC0600000
    engine_limit = 0xC08E0000 if args.engine_cached else 0xC06E0000
    if (record.get("source_wad_profile") != "doom2" or
            record.get("destination") != f"0x{engine_base:08x}" or
            not isinstance(record.get("entry_address"), str) or
            record.get("file_bytes") != len(blob) or
            not 0 < record.get("memory_bytes", 0) < engine_limit - engine_base or
            record.get("relocated_sha256") != hashlib.sha256(blob).hexdigest()):
        raise ValueError("Doom 2 relocated engine identity or geometry mismatch")
    tool = args.toolchain_bin.resolve()
    symbols = subprocess.check_output([str(tool / "i960-elf-nm"), "-n",
                                       str(args.engine_elf)], text=True)
    names = {"_doom_engine_entry", "_doom_engine_result"}
    found = {parts[-1]: int(parts[0], 16) for row in symbols.splitlines()
             if len(parts := row.split()) == 3 and parts[-1] in names}
    if (set(found) != names or
            engine_base + found["_doom_engine_entry"] != int(record["entry_address"], 16) or
            found["_doom_engine_result"] + 48 > record["memory_bytes"]):
        raise ValueError(f"engine symbols changed: {found}")
    engine = args.engine.resolve()
    if '"' in str(engine) or "\n" in str(engine):
        raise ValueError("engine path cannot be quoted in assembler")
    args.out.mkdir(parents=True)
    out = args.out.resolve()
    src = Path(__file__).resolve().parent
    (out / "engine_stage_identity.h").write_text(
        f"#define ENGINE_FILE_BYTES {len(blob)}u\n"
        f"#define ENGINE_SPAN_BYTES {record['memory_bytes']}u\n"
        f"#define ENGINE_FILE_FNV 0x{fnv32(blob):08x}u\n"
        f"#define ENGINE_ENTRY_ADDRESS 0x{engine_base + found['_doom_engine_entry']:08x}u\n"
        f"#define ENGINE_RESULT_ADDRESS 0x{engine_base + found['_doom_engine_result']:08x}u\n")
    (out / "engine_blob.S").write_text(
        '.section .rodata,"a"\n.globl _engine_blob_start\n_engine_blob_start:\n'
        f'.incbin "{engine}"\n.globl _engine_blob_end\n_engine_blob_end:\n')
    def run(*words):
        subprocess.run([str(x) for x in words], check=True)
    for name, source in (("runner", src / "runner.c"),
                         ("runner_entry", src / "runner_entry.S"),
                         ("arena", ROOT / "loader/segmented/arena.c"),
                         ("heap", ROOT / "game/doom/runtime/heap.c"),
                         ("engine_blob", out / "engine_blob.S")):
        run(tool / "i960-coff-gcc", "-mrp", "-Os", "-fno-builtin", "-ffreestanding",
            *(["-DDOOM_HOIST_FRAME_FNV"] if args.hoist_frame_fnv or args.select_frame_fnv else []),
            *(["-DDOOM_SELECT_FRAME_FNV"] if args.select_frame_fnv else []),
            *(["-DDOOM_CONTINUOUS"] if args.continuous else []),
            *(["-DDOOM_CACHE_UPPER"] if args.cache_upper else []),
            *(["-DDOOM_LOWER_APP_PAGES"] if args.lower_app_pages else []),
            *(["-DDOOM_ENGINE_CACHED"] if args.engine_cached else []),
            "-DI960_TARGET", "-I", out, "-c", source, "-o", out / (name + ".o"))
    run(tool / "i960-elf-ld", "-T", src / "runner.ld", "-Map", out / "runner.map",
        "-o", out / "runner.elf", *(out / (name + ".o") for name in
          ("runner_entry", "runner", "arena", "heap", "engine_blob")))
    run(tool / "i960-elf-objcopy", "-O", "binary", out / "runner.elf", out / "runner.bin")
    runner_symbols = subprocess.check_output([str(tool / "i960-elf-nm"), "-n",
                                              str(out / "runner.elf")], text=True)
    (out / "runner.symbols").write_text(runner_symbols)
    entries = [row.split()[0] for row in runner_symbols.splitlines()
               if row.split() and row.split()[-1] == "_ram_payload_entry"]
    if entries != ["c0710000"]:
        raise ValueError("RAM1 entry changed")
    image = (out / "runner.bin").read_bytes()
    if not image or len(image) > 0xc0000:
        raise ValueError("runner exceeds RAM1 payload window")
    image = image.ljust((len(image) + 4095) & ~4095, b"\x00")
    (out / "runner-page.bin").write_bytes(image)
    (out / "runner-manifest.json").write_text(json.dumps(describe(image, 0), indent=2) + "\n")
    (out / "runner-mode.json").write_text(json.dumps({"continuous": args.continuous,
        **({"hoist_frame_fnv": True} if args.hoist_frame_fnv or args.select_frame_fnv else {}),
        **({"eng1_version": 2} if args.select_frame_fnv else {}),
        "cache_upper": args.cache_upper,
        "engine_cached": args.engine_cached,
        "lower_app_pages": args.lower_app_pages or args.cache_upper,
        "engine_sha256": record["relocated_sha256"], "flash_writes": 0}, indent=2) + "\n")
    print(json.dumps({"payload_bytes": len(image), "engine_sha256": record["relocated_sha256"],
                      "payload_sha256": hashlib.sha256(image).hexdigest(), "flash_writes": 0}, indent=2))


if __name__ == "__main__":
    main()
