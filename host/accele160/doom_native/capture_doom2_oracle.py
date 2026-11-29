#!/usr/bin/env python3
"""Capture deterministic first two Doom 2 frames from the optimized host build."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True,
                        help="isolated project root with the Doom 2 startup source")
    parser.add_argument("--build", type=Path, required=True,
                        help="Doom 2 host32 platform build")
    parser.add_argument("--newlib", type=Path, required=True)
    parser.add_argument("--wad", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    options = json.loads((args.build / "build.json").read_text())
    if not (options.get("doom2") and options.get("persistent_play") and
            options.get("runtime_flat") and options.get("target") == "host32" and
            options.get("undefined") in ([], ["_GLOBAL_OFFSET_TABLE_"])):
        raise ValueError("optimized Doom 2 host build is not accepted")
    args.out.mkdir(parents=True)
    original = (args.source / "game/doom/runtime/startup/native.c").read_text()
    begin = original.index("static int mark(")
    end = original.index("\n#endif", begin)
    marker = '''static unsigned frame_count;
static int mark(unsigned stage,unsigned x,unsigned y,unsigned z){
 if(stage==100){
  if(z!=frame_count+1u)return 0;
  frame_count=z;
  if(z==2u){stop=1;return -1;}
  return 1;
 }
 return owner()&&doom_checkpoint_put(checkpoints,1,reads,stage,x,y,z);
}'''
    source = (original[:begin] + marker + original[end:]).replace(
        '"checkpoint_log.h"', '"../runtime/startup/checkpoint_log.h"').replace(
        '"../platform/platform.h"', '"../runtime/platform/platform.h"').replace(
        '"../heap.h"', '"../runtime/heap.h"')
    (args.out / "oracle-native.c").write_text(source)
    flags = ["-m32", "-Os", "-fno-builtin", "-funsigned-char",
             "-D__SINGLE_THREAD__", "-DDOOM_CHECKPOINTS", "-DDOOM_VISIBLE",
             "-I" + str(args.source / "game/doom/play"),
             "-I" + str(args.newlib / "newlib/libc/include"),
             "-fsanitize=address,undefined", "-g"]
    def run(*cmd):
        subprocess.run([str(x) for x in cmd], check=True)
    original_obj = args.out / "oracle-native.o"
    private_obj = args.out / "oracle-native-private.o"
    run("gcc", *flags, "-c", args.out / "oracle-native.c", "-o", original_obj)
    run("objcopy", "--redefine-syms=" + str(args.build / "rename.txt"),
        original_obj, private_obj)
    objects = [private_obj, args.build / "doom-platform.o"]
    for source_path in (args.source / "game/doom/runtime/heap.c",
                        args.source / "loader/segmented/arena.c"):
        obj = args.out / (source_path.stem + ".o")
        run("gcc", *flags, "-c", source_path, "-o", obj)
        objects.append(obj)
    executable = args.out / "oracle-native"
    run("gcc", "-m32", "-no-pie", *objects, "-fsanitize=address,undefined",
        "-o", executable)
    rows = []
    for index in range(2):
        trace = args.out / f"oracle-{index}.requests.bin"
        checkpoints = args.out / f"oracle-{index}.checkpoints.bin"
        completed = subprocess.run([str(executable), str(args.wad), "0",
                                    str(trace), str(checkpoints)],
                                   capture_output=True, timeout=120)
        (args.out / f"oracle-{index}.bin").write_bytes(completed.stdout)
        (args.out / f"oracle-{index}.log").write_bytes(completed.stderr)
        if completed.returncode or len(completed.stdout) != 80 + 131072:
            raise RuntimeError(f"oracle run {index} failed: rc={completed.returncode}, "
                               f"bytes={len(completed.stdout)}, "
                               f"stderr={completed.stderr[-1000:]!r}")
        words = struct.unpack_from("<20I", completed.stdout)
        if words[0:3] != (0x454E4750, 2, 6291456) or words[5] != 2 or words[10] != 1:
            raise RuntimeError("oracle engine result mismatch")
        frames = completed.stdout[80:]
        rows.append({"output_sha256": sha(completed.stdout),
                     "requests_sha256": sha(trace.read_bytes()),
                     "request_count": len(trace.read_bytes()) // 8,
                     "frame0_sha256": sha(frames[:65536]),
                     "frame1_sha256": sha(frames[65536:]),
                     "frame0_pixels_sha256": sha(frames[:64000]),
                     "frame1_pixels_sha256": sha(frames[65536:65536 + 64000]),
                     "engine_result": list(words[:12]),
                     "extra": list(words[12:20])})
    if rows[0] != rows[1] or (args.out / "oracle-0.requests.bin").read_bytes() != (
            args.out / "oracle-1.requests.bin").read_bytes():
        raise RuntimeError("Doom 2 first frames or requests are not deterministic")
    (args.out / "oracle.json").write_text(json.dumps({"doom2_wad_sha256": sha(args.wad.read_bytes()),
        "engine_sha256": options["image_sha256"], "runs": rows,
        "deterministic": True}, indent=2) + "\n")
    print("PASS two deterministic Doom 2 frames and exact WAD request trace")


if __name__ == "__main__":
    main()
