"""Serve exact, checked 4 KiB card-initiated WAD1 reads over RAM1 BAR pages."""
import hashlib
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "host/accele160/flash"))
sys.path.insert(0, str(ROOT / "rtems/accele160/ram_loader"))
from run_ram_payload import CONTROL, DATA  # noqa: E402
from manifest import fnv32  # noqa: E402

BASE = 160
MAGIC = 0x31444157
VERSION = 1
PENDING = 1
DONE = 2
PAGE = 4096
DOOM2_BYTES = 14604584
DOOM2_SHA256 = "10d67824b11025ddd9198e8cfc87ca335ee6e2d3e63af4180fa9b8a471893255"


class Wad1:
    def __init__(self, ram1, wad_path, epoch):
        self.ram1 = ram1
        self.wad_path = Path(wad_path)
        self.epoch = epoch
        self.fd = None
        self.sequence = 0
        self.reads = []

    def __enter__(self):
        self.fd = os.open(self.wad_path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            if os.fstat(self.fd).st_size != DOOM2_BYTES:
                raise ValueError("Doom 2 WAD length differs from pinned file")
            digest = hashlib.sha256()
            for offset in range(0, DOOM2_BYTES, 1 << 20):
                digest.update(os.pread(self.fd, min(1 << 20, DOOM2_BYTES - offset), offset))
            if digest.hexdigest() != DOOM2_SHA256:
                raise ValueError("Doom 2 WAD SHA-256 differs from pinned file")
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, exc_type, exc, tb):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def _word(self, offset):
        return self.ram1.word(BASE + offset)

    def _write(self, offset, value):
        self.ram1.write_word(BASE + offset, value)

    def poll(self):
        """Serve at most one new request; return True only if one was served."""
        if self.fd is None:
            raise RuntimeError("WAD1 source is not open")
        self.ram1.map_page(CONTROL)
        request = self._word(3)
        if request == self.sequence:
            return False
        if request != self.sequence + 1 or self._word(6) != self.sequence:
            raise RuntimeError("WAD1 request/reply order mismatch")
        if (self._word(0) != MAGIC or self._word(1) != VERSION or
                self._word(2) != self.epoch or self._word(10) != PENDING):
            raise RuntimeError("WAD1 identity, epoch or state mismatch")
        offset, length = self._word(4), self._word(5)
        if not 0 < length <= PAGE or offset > DOOM2_BYTES or length > DOOM2_BYTES - offset:
            raise RuntimeError("WAD1 request outside pinned Doom 2 WAD")
        data = os.pread(self.fd, length, offset)
        if len(data) != length:
            raise RuntimeError("short Doom 2 WAD read")
        self.ram1.map_page(DATA)
        self.ram1.bar[4096:4096 + length] = data
        if self.ram1.bar[4096:4096 + length] != data:
            raise RuntimeError("WAD1 PCI data readback mismatch")
        self.ram1.map_page(CONTROL)
        if (self._word(3) != request or self._word(2) != self.epoch or
                self._word(4) != offset or self._word(5) != length):
            raise RuntimeError("WAD1 request changed while servicing")
        digest = fnv32(data)
        self._write(7, length)
        self._write(8, digest)
        self._write(9, 0)
        self._write(10, DONE)
        self._write(6, request)  # reply publish last
        self.sequence = request
        self.reads.append({"sequence": request, "offset": offset,
                           "length": length, "fnv32": f"0x{digest:08x}"})
        return True
