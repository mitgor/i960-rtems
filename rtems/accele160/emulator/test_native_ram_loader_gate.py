#!/usr/bin/env python3
"""Run the compiled RAM1 service and first payload in the i960 interpreter."""
import argparse
import json
from pathlib import Path
import socket
import struct
import subprocess
import tempfile
import time

CONTROL = 0xC0805000
DATA = 0xC0807000
LOAD = 0xC0710000


def fnv32(data):
    value = 2166136261
    for byte in data:
        value = ((value ^ byte) * 16777619) & 0xFFFFFFFF
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emulator", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-s3-flash", action="store_true")
    parser.add_argument("--expected-return", type=lambda x: int(x, 0),
                        default=0x9601ABCD)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    payload = args.payload.read_bytes()
    manifest = json.loads(args.manifest.read_text())
    if len(payload) != 4096 or manifest["image_bytes"] != len(payload):
        raise ValueError("first payload is exactly one page")
    with tempfile.TemporaryDirectory(prefix="accele160-ram1-") as temporary:
        sock = Path(temporary) / "bridge.sock"
        log = args.output.with_suffix(".emu.log")
        with log.open("w") as output:
            command_line = [str(args.emulator.resolve()),
                str(args.image.resolve()), "4000000", "--board-id=11",
                "--quiet-trace", "--model-config-retry",
                f"--bridge-socket={sock}"]
            if args.model_s3_flash:
                command_line.append("--model-s3-flash")
            process = subprocess.Popen(command_line, stdout=output,
                                       stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 30
                while not sock.exists():
                    if process.poll() is not None:
                        raise RuntimeError("interpreter exited before bridge")
                    if time.monotonic() > deadline:
                        raise TimeoutError("interpreter bridge did not appear")
                    time.sleep(0.05)
                with socket.socket(socket.AF_UNIX) as connection:
                    connection.connect(str(sock))
                    wire = connection.makefile("rwb", buffering=0)

                    def command(line):
                        wire.write((line + "\n").encode())
                        reply = wire.readline().strip()
                        if len(reply) != 8 or reply == b"ERR":
                            raise RuntimeError(f"{line[:80]}: {reply!r}")
                        return int(reply, 16)

                    def read(address):
                        return command(f"R {address:08x} 4 0")

                    def write(address, value):
                        command(f"W {address:08x} 4 {value:08x}")

                    def submit(seq, opcode, index=0, length=0, digest=0,
                               budget=20000000):
                        for offset, value in ((12, opcode), (16, index),
                                              (20, length), (24, digest),
                                              (4, seq)):
                            write(CONTROL + offset, value)
                        cycles = 0
                        while read(CONTROL + 8) != seq:
                            if cycles >= budget:
                                raise TimeoutError(f"RAM1 opcode {opcode} unacknowledged")
                            step = min(1000000, budget - cycles)
                            command(f"S {step}")
                            cycles += step
                        return {"status": read(CONTROL + 28),
                                "state": read(CONTROL + 32),
                                "next": read(CONTROL + 36), "cycles": cycles}

                    if read(0xC0001F1C) != 0x50415353:
                        raise AssertionError("RTEMS did not pass")
                    if read(0xC0801000) != 0x31445055:
                        raise AssertionError("UPD1 base service missing")
                    if read(CONTROL) != 0x314D4152 or read(CONTROL + 40) != 1:
                        raise AssertionError("RAM1 service missing")
                    results = {"before_begin": submit(1, 2, 0, 4096, 0)}
                    if results["before_begin"]["status"] != 2:
                        raise AssertionError("chunk before begin accepted")
                    digest = bytes.fromhex(manifest["sha256"])
                    for pos in range(0, 32, 4):
                        write(CONTROL + 128 + pos,
                              struct.unpack_from("<I", digest, pos)[0])
                    write(CONTROL + 44, 0)
                    results["begin"] = submit(2, 1, length=len(payload))
                    if (results["begin"]["status"],
                            results["begin"]["state"]) != (0, 1):
                        raise AssertionError(f"begin failed: {results['begin']}")
                    for pos in range(0, 4096, 64):
                        command(f"B {DATA + pos:08x} {payload[pos:pos + 64].hex()}")
                    results["bad_digest"] = submit(3, 2, 0, 4096, 0)
                    if results["bad_digest"]["status"] != 4:
                        raise AssertionError("bad page digest accepted")
                    results["chunk"] = submit(4, 2, 0, 4096, fnv32(payload))
                    if (results["chunk"]["status"],
                            results["chunk"]["next"]) != (0, 1):
                        raise AssertionError(f"chunk failed: {results['chunk']}")
                    if read(LOAD) != struct.unpack_from("<I", payload)[0]:
                        raise AssertionError("loaded page differs")
                    results["seal"] = submit(5, 3)
                    if (results["seal"]["status"],
                            results["seal"]["state"]) != (0, 2):
                        raise AssertionError(f"seal failed: {results['seal']}")
                    results["run"] = submit(6, 4)
                    run_word = read(CONTROL + 48)
                    if (results["run"]["status"], results["run"]["state"],
                            run_word) != (0, 3, args.expected_return):
                        raise AssertionError(f"run failed: {results['run']}, 0x{run_word:08x}, "
                            f"sid1={[f'{read(CONTROL + i * 4):08x}' for i in range(13, 18)]}")
                    receipt = {"gate": "native-ram1-first-payload",
                               "image_sha256": manifest["sha256"],
                               "results": results,
                               "return_word": f"0x{run_word:08x}",
                               "s3_model": args.model_s3_flash,
                               "flash_programmed": False,
                               "physical_card_tested": False,
                               "result": "PASS"}
                    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
                    print(args.output)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()
