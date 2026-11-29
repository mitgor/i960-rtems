#!/usr/bin/env python3
"""Two Linux guest fault runs against virtual UPD1 and production NativeStage."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

EXPECTED = {
    "pending": ("__UPD1_FAULT_BEGIN__ case=pending",
                "__UPD1_FAULT_PENDING_REJECTED__", "__UPD1_FAULT_END__"),
    "active": ("__UPD1_FAULT_BEGIN__ case=active",
               "__UPD1_FAULT_CORRUPT_REJECTED__",
               "__UPD1_FAULT_INTERRUPTED__",
               "__UPD1_FAULT_RECOVERED__",
               "__UPD1_FAULT_MAPPING_RESTORED__", "__UPD1_FAULT_END__"),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def one_case(args, case):
    out = args.output_dir
    serial = out / f"{case}.serial.log"
    qemu_log = out / f"{case}.qemu.log"
    emu_log = out / f"{case}.emu.log"
    with tempfile.TemporaryDirectory(prefix=f"accele160-upd1-{case}-") as tmp:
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
                    if emulator.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError("i960 emulator failed before bridge")
                    time.sleep(0.05)
                device = (f"accele160-probe,addr=05.1,bridge-socket={bridge},"
                          f"step-on-upd1={'on' if case == 'active' else 'off'},"
                          "trace-limit=40")
                qemu = subprocess.Popen([str(args.qemu.resolve()), "-L",
                    "/opt/homebrew/share/qemu", "-machine", "pc,accel=tcg",
                    "-m", "512", "-display", "none", "-serial",
                    f"file:{serial.resolve()}", "-monitor", "none",
                    "-no-reboot", "-device",
                    "accele160-pci-bridge,addr=05.0,multifunction=on",
                    "-device", device, "-kernel", str(args.kernel.resolve()),
                    "-initrd", str(args.initrd.resolve()), "-append",
                    f"console=ttyS0 rdinit=/init upd1_case={case}",
                    "-bios", "/opt/homebrew/share/qemu/bios.bin"],
                    stdout=subprocess.DEVNULL, stderr=qemu_stream)
                deadline = time.monotonic() + (args.seconds if case == "active" else 60)
                while time.monotonic() < deadline:
                    data = serial.read_text(errors="replace") if serial.exists() else ""
                    if "__UPD1_FAULT_END__" in data:
                        break
                    if qemu.poll() is not None or emulator.poll() is not None:
                        raise RuntimeError("QEMU or i960 emulator exited early")
                    time.sleep(0.25)
                else:
                    raise TimeoutError(f"{case} guest timed out")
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
    markers = {marker: marker in data for marker in EXPECTED[case]}
    result = {"case": case, "result": "PASS" if all(markers.values()) and
              "__UPD1_FAULT_FAIL__" not in data and "Traceback" not in data else "FAIL",
              "markers": markers, "flash_programmed": False,
              "physical_card_tested": False}
    (out / f"{case}.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("qemu", "emulator", "image", "kernel", "initrd", "output-dir"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=240)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if any((args.output_dir / f"{case}.json").exists() for case in EXPECTED):
        raise FileExistsError("fault receipt already exists")
    results = [one_case(args, case) for case in ("pending", "active")]
    receipt = {"gate": "upd1-linux-guest-faults-v1",
        "result": "PASS" if all(x["result"] == "PASS" for x in results) else "FAIL",
        "image_sha256": sha(args.image), "initrd_sha256": sha(args.initrd),
        "qemu_sha256": sha(args.qemu), "emulator_sha256": sha(args.emulator),
        "kernel_sha256": sha(args.kernel), "cases": results,
        "flash_programmed": False, "physical_card_tested": False}
    (args.output_dir / "fault-gate.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(args.output_dir / "fault-gate.json", receipt["result"])
    if receipt["result"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
