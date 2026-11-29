#!/usr/bin/env python3
"""Linux guest fault cases for the production UPD1 NativeStage class."""
import ctypes
import json
import mmap
import os
from pathlib import Path
import struct
import subprocess
import sys

sys.path.insert(0, "/opt/upd1/host/accele160/flash")
from prepare_native_update import fnv32  # noqa: E402
from stage_native_update import (BAR_PAGE, CONTROL_PIATVR, DATA_PIATVR,
    DEFAULT_PIATVR, MAGIC, NativeStage)  # noqa: E402

BDF = "0000:00:05.1"
TARGET = Path("/target.bin")
MANIFEST = Path("/manifest.json")


def state(stage):
    stage.map_page(CONTROL_PIATVR)
    return stage.read_word(8), stage.read_word(9)


def digests(stage, manifest):
    stage.map_page(CONTROL_PIATVR)
    for start, digest in ((128, manifest["base_sha256"]),
                          (160, manifest["target_sha256"])):
        raw = bytes.fromhex(digest)
        for pos in range(0, 32, 4):
            stage.write_word((start + pos) // 4,
                             struct.unpack_from("<I", raw, pos)[0])


def upload(stage, data):
    stage.map_page(DATA_PIATVR)
    for pos in range(0, BAR_PAGE, 4):
        stage.write_word(pos // 4, struct.unpack_from("<I", data, pos)[0])
    readback = b"".join(stage.read_word(pos // 4).to_bytes(4, "little")
                        for pos in range(0, BAR_PAGE, 4))
    assert readback == data, "guest data page readback mismatch"


def pending():
    """Publish a request without clocking the i960, then reject it safely."""
    config = f"/sys/bus/pci/devices/{BDF}/config"
    resource = f"/sys/bus/pci/devices/{BDF}/resource0"
    with open(config, "r+b", buffering=0) as cfg, open(resource, "r+b", buffering=0) as fd:
        assert os.pread(cfg.fileno(), 4, 0x44) == bytes.fromhex("000000c0")
        with mmap.mmap(fd.fileno(), 8192, access=mmap.ACCESS_WRITE) as bar:
            os.pwrite(cfg.fileno(), bytes.fromhex("000080c0"), 0x44)
            assert ctypes.c_uint32.from_buffer(bar, BAR_PAGE).value == MAGIC
            assert ctypes.c_uint32.from_buffer(bar, BAR_PAGE + 40).value == 2
            assert ctypes.c_uint32.from_buffer(bar, BAR_PAGE + 8).value == 0
            ctypes.c_uint32.from_buffer(bar, BAR_PAGE + 12).value = 1
            ctypes.c_uint32.from_buffer(bar, BAR_PAGE + 4).value = 1
            assert ctypes.c_uint32.from_buffer(bar, BAR_PAGE + 8).value == 0
    # Leave PIATVR at the control page, as a killed publishing process could.
    try:
        with NativeStage(BDF, require_idle=False):
            raise AssertionError("pending command was accepted")
    except RuntimeError as error:
        assert "pending or its result is uncertain" in str(error), error
    baseline = subprocess.check_output(["setpci", "-s", BDF, "44.l"], text=True).strip()
    assert baseline == DEFAULT_PIATVR
    print("__UPD1_FAULT_PENDING_REJECTED__ seq=1 ack=0 mapping-restored=1", flush=True)


def corrupt():
    manifest = json.loads(MANIFEST.read_text())
    good = TARGET.read_bytes()[:BAR_PAGE]
    bad = bytearray(good)
    bad[0] ^= 1
    with NativeStage(BDF) as stage:
        digests(stage, manifest)
        assert stage.command(stage.sequence + 1, 1, timeout=60) == (1, 0)
        upload(stage, bad)
        try:
            stage.command(stage.sequence + 1, 2, 0, BAR_PAGE, fnv32(good))
        except RuntimeError as error:
            assert "returned 4" in str(error), error
        else:
            raise AssertionError("corrupt chunk was accepted")
        assert state(stage) == (1, 0)
        assert stage.abort() == (0, 0)
        print(f"__UPD1_FAULT_CORRUPT_REJECTED__ seq={stage.sequence} next=0",
              flush=True)


def interrupt():
    manifest = json.loads(MANIFEST.read_text())
    good = TARGET.read_bytes()[:BAR_PAGE]
    # os._exit deliberately skips NativeStage.__exit__ and leaves PIATVR stale.
    with NativeStage(BDF) as stage:
        digests(stage, manifest)
        assert stage.command(stage.sequence + 1, 1, timeout=60) == (1, 0)
        upload(stage, good)
        assert stage.command(stage.sequence + 1, 2, 0, BAR_PAGE,
                             fnv32(good)) == (1, 1)
        stage.map_page(DATA_PIATVR)
        print(f"__UPD1_FAULT_INTERRUPTED__ seq={stage.sequence} next=1",
              flush=True)
        os._exit(0)


def recover():
    with NativeStage(BDF, require_idle=False) as stage:
        assert state(stage) == (1, 1)
        assert stage.abort() == (0, 0)
        print(f"__UPD1_FAULT_RECOVERED__ seq={stage.sequence} state=0",
              flush=True)
    baseline = subprocess.check_output(["setpci", "-s", BDF, "44.l"], text=True).strip()
    assert baseline == DEFAULT_PIATVR
    print("__UPD1_FAULT_MAPPING_RESTORED__", flush=True)


if __name__ == "__main__":
    {"pending": pending, "corrupt": corrupt,
     "interrupt": interrupt, "recover": recover}[sys.argv[1]]()
