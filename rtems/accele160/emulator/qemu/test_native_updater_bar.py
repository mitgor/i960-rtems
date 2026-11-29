#!/usr/bin/env python3
"""Check one full UPD1 data page through QEMU PCI BAR and i960 DRAM."""
import argparse
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qemu", type=Path, required=True)
    parser.add_argument("--emulator", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--sample-image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    image = args.image.read_bytes()
    sample_image = args.sample_image.read_bytes()
    if len(image) != 0x100000 or len(sample_image) != 0x100000:
        raise ValueError("expected two 1 MiB images")
    sample = sample_image[0x41000:0x42000]
    with tempfile.TemporaryDirectory(prefix="accele160-upd1-bar-") as directory:
        bridge = Path(directory) / "bridge.sock"
        emu_log = args.output.with_suffix(".emu.log")
        qemu_log = args.output.with_suffix(".qemu.log")
        with emu_log.open("w") as emu_stream:
            emulator = subprocess.Popen([str(args.emulator.resolve()),
                str(args.image.resolve()), "4000000", "--board-id=11",
                "--quiet-trace", f"--bridge-socket={bridge}"],
                stdout=emu_stream, stderr=subprocess.STDOUT)
            qemu = None
            try:
                deadline = time.monotonic() + 30
                while not bridge.exists():
                    if emulator.poll() is not None:
                        raise RuntimeError("emulator exited before bridge")
                    if time.monotonic() > deadline:
                        raise TimeoutError("emulator bridge timeout")
                    time.sleep(0.05)
                with qemu_log.open("w") as qemu_stream:
                    qemu = subprocess.Popen([str(args.qemu.resolve()),
                        "-machine", "pc", "-m", "64", "-display", "none",
                        "-nodefaults", "-accel", "qtest",
                        "-device", "accele160-pci-bridge,addr=05.0,multifunction=on",
                        "-device", f"accele160-probe,addr=05.1,bridge-socket={bridge}",
                        "-qtest", "stdio"], stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE, stderr=qemu_stream,
                        text=True, bufsize=1)

                    def qtest(line):
                        qemu.stdin.write(line + "\n")
                        qemu.stdin.flush()
                        result = qemu.stdout.readline().strip()
                        if not result.startswith("OK"):
                            raise RuntimeError(f"qtest {line[:80]}: {result}")
                        return int(result.split()[1], 0) if len(result.split()) > 1 else None

                    qtest("outl 0xcf8 0x80002900")
                    if qtest("inl 0xcfc") != 0x00501069:
                        raise AssertionError("virtual RAID function missing")
                    qtest("outl 0xcf8 0x80002910")
                    qtest("outl 0xcfc 0xf0000008")
                    qtest("outl 0xcf8 0x80002904")
                    qtest("outw 0xcfc 0x0002")
                    qtest("outl 0xcf8 0x80002944")
                    if qtest("inl 0xcfc") != 0xc0000000:
                        raise AssertionError("unexpected PIATVR baseline")
                    qtest("outl 0xcfc 0xc0800000")
                    if qtest("readl 0xf0001000") != 0x31445055 or \
                       qtest("readl 0xf0001028") != 1:
                        raise AssertionError("UPD1 control page not visible through BAR")
                    qtest("outl 0xcfc 0xc0802000")
                    qtest(f"write 0xf0001000 4096 0x{sample.hex()}")
                    for offset in (0, 4, 0x800, 0xffc):
                        expected = int.from_bytes(sample[offset:offset + 4], "little")
                        if qtest(f"readl {0xf0001000 + offset:#x}") != expected:
                            raise AssertionError(f"BAR data mismatch at {offset:#x}")
                    qtest("outl 0xcfc 0xc0800000")
                    if qtest("readl 0xf0001000") != 0x31445055:
                        raise AssertionError("control remap failed")
                    qtest("outl 0xcfc 0xc0000000")
                qemu.terminate()
                qemu.communicate(timeout=5)
                qemu = None
                with socket.socket(socket.AF_UNIX) as connection:
                    connection.connect(str(bridge))
                    wire = connection.makefile("rwb", buffering=0)
                    readback = bytearray()
                    for offset in range(0, 4096, 4):
                        wire.write(f"R {0xc0803000 + offset:08x} 4 0\n".encode())
                        answer = wire.readline().strip()
                        if len(answer) != 8:
                            raise RuntimeError("bridge readback failed")
                        readback += int(answer, 16).to_bytes(4, "little")
                if readback != sample:
                    raise AssertionError("full controller DRAM page differs from PCI upload")
                receipt = {"gate": "native-updater-virtual-bar-page-v1",
                    "firmware_sha256": hashlib.sha256(image).hexdigest(),
                    "sample_sha256": hashlib.sha256(sample).hexdigest(),
                    "bytes": len(sample), "control_magic_via_bar": True,
                    "piatvr_values": ["c0000000", "c0800000", "c0802000",
                                      "c0800000", "c0000000"],
                    "full_i960_ram_readback_matches": True,
                    "flash_programmed": False, "result": "PASS"}
                args.output.write_text(json.dumps(receipt, indent=2) + "\n")
                print(args.output)
            finally:
                if qemu is not None:
                    qemu.terminate()
                    qemu.communicate(timeout=5)
                emulator.terminate()
                emulator.wait(timeout=5)


if __name__ == "__main__":
    main()
