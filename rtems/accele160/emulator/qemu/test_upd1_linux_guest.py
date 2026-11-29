#!/usr/bin/env python3
"""Run Linux sysfs BAR staging and abort against the virtual UPD1 card."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("qemu", "emulator", "image", "kernel", "initrd", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=240)
    parser.add_argument("--python-client", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    serial = args.output.with_suffix(".serial.log")
    qemu_log = args.output.with_suffix(".qemu.log")
    emu_log = args.output.with_suffix(".emu.log")
    with tempfile.TemporaryDirectory(prefix="accele160-upd1-linux-") as tmp:
        bridge = Path(tmp) / "bridge.sock"
        with emu_log.open("w") as emu_stream, qemu_log.open("w") as qemu_stream:
            emulator = subprocess.Popen([str(args.emulator.resolve()),
                str(args.image.resolve()), "40000000", "--board-id=11",
                "--quiet-trace", f"--bridge-socket={bridge}"],
                stdout=emu_stream, stderr=subprocess.STDOUT)
            qemu = None
            try:
                deadline = time.monotonic() + 30
                while not bridge.exists():
                    if emulator.poll() is not None:
                        raise RuntimeError("i960 emulator exited before bridge")
                    if time.monotonic() >= deadline:
                        raise TimeoutError("i960 bridge not ready")
                    time.sleep(0.05)
                qemu = subprocess.Popen([str(args.qemu.resolve()), "-L",
                    "/opt/homebrew/share/qemu", "-machine",
                    "pc,accel=tcg", "-m", "512", "-display", "none",
                    "-serial", f"file:{serial.resolve()}", "-monitor", "none",
                    "-no-reboot", "-device",
                    "accele160-pci-bridge,addr=05.0,multifunction=on",
                    "-device", f"accele160-probe,addr=05.1,bridge-socket={bridge},"
                    "step-on-upd1=on,trace-limit=40",
                    "-kernel", str(args.kernel.resolve()), "-initrd",
                    str(args.initrd.resolve()), "-append",
                    "console=ttyS0 rdinit=/init", "-bios",
                    "/opt/homebrew/share/qemu/bios.bin"],
                    stdout=subprocess.DEVNULL, stderr=qemu_stream)
                deadline = time.monotonic() + args.seconds
                while time.monotonic() < deadline:
                    data = serial.read_text(errors="replace") if serial.exists() else ""
                    if "__UPD1_GUEST_END__" in data:
                        break
                    if qemu.poll() is not None or emulator.poll() is not None:
                        raise RuntimeError("guest or i960 emulator exited early")
                    time.sleep(0.5)
                else:
                    raise TimeoutError("Linux guest UPD1 sequence timed out")
            finally:
                if qemu is not None:
                    qemu.terminate()
                    try:
                        qemu.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        qemu.kill()
                        qemu.wait()
                emulator.terminate()
                try:
                    emulator.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    emulator.kill()
                    emulator.wait()
                emu_stream.flush()
                with emu_log.open("rb") as source, gzip.open(str(emu_log) + ".gz", "wb", compresslevel=6) as compressed:
                    shutil.copyfileobj(source, compressed)
                emu_log.unlink()
    data = serial.read_text(errors="replace")
    expected = (("__UPD1_GUEST_BEGIN__", "__UPD1_INTERRUPTED__",
        "__UPD1_PY_ABORT1__", "__UPD1_PY_SEAL__", "__UPD1_PY_ABORT2__",
        "__UPD1_GUEST_END__") if args.python_client else
        ("__UPD1_GUEST_BEGIN__", "__UPD1_INTERRUPTED__",
         "__UPD1_ABORT__", "__UPD1_STAGE__ chunks=256", "__UPD1_GUEST_END__"))
    abort_count = (data.count("__UPD1_PY_ABORT") if args.python_client else
                   data.count("__UPD1_ABORT__"))
    passed = all(item in data for item in expected) and abort_count == 2
    passed = passed and "__UPD1_GUEST_FAIL_" not in data and "UPD1 guest:" not in data
    receipt = {"gate": "upd1-linux-guest-python-host-v2" if args.python_client else
               "upd1-linux-guest-sysfs-v2",
        "result": "PASS" if passed else "FAIL",
        "image_sha256": hashlib.sha256(args.image.read_bytes()).hexdigest(),
        "initrd_sha256": hashlib.sha256(args.initrd.read_bytes()).hexdigest(),
        "qemu_sha256": hashlib.sha256(args.qemu.read_bytes()).hexdigest(),
        "emulator_sha256": hashlib.sha256(args.emulator.read_bytes()).hexdigest(),
        "kernel_sha256": hashlib.sha256(args.kernel.read_bytes()).hexdigest(),
        "markers": {item: item in data for item in expected},
        "abort_count": abort_count,
        "physical_card_tested": False, "flash_programmed": False}
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(args.output, receipt["result"])
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
