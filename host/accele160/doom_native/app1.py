"""APP1 control page protocol for a persistent RAM1 payload."""
import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
from run_ram_payload import CONTROL

BASE = 128
MAGIC = 0x31505041
VERSION = 1
READY = 1
STOPPED = 2
FAULT = 3
PING = 1
STOP = 2
WAD_PROBE = 3
PING_XOR = 0xA960D00D
RETURN_OK = 0x9601A001


class App1:
    def __init__(self, ram1, epoch):
        if not 0 < epoch < 0x100000000:
            raise ValueError("APP1 epoch must be a nonzero u32")
        self.ram1 = ram1
        self.epoch = epoch
        self.sequence = 0

    def word(self, offset):
        self.ram1.map_page(CONTROL)
        return self.ram1.word(BASE + offset)

    def write_word(self, offset, value):
        self.ram1.map_page(CONTROL)
        self.ram1.write_word(BASE + offset, value)

    def prepare(self):
        self.ram1.map_page(CONTROL)
        if self.ram1.pending_run is not None or self.ram1.word(8) != 2:
            raise RuntimeError("APP1 requires a sealed RAM1 image before RUN")
        self.ram1.map_page(CONTROL)
        for offset in range(11):
            self.ram1.write_word(BASE + offset, 0)
        self.ram1.write_word(BASE + 2, self.epoch)

    def wait_ready(self, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.word(0) == MAGIC:
                if self.word(1) != VERSION or self.word(2) != self.epoch:
                    raise RuntimeError("APP1 version or epoch mismatch")
                state = self.word(3)
                if state == READY and self.word(7) == 0:
                    if not 0xC06E0000 <= self.word(11) < 0xC06F0000:
                        raise RuntimeError("APP1 private stack was not entered")
                    return
                if state == FAULT:
                    raise RuntimeError(f"APP1 card fault {self.word(10):08x}")
                raise RuntimeError(f"APP1 unexpected initial state {state}")
            returned = self.ram1.poll_run_return()
            if returned is not None:
                raise RuntimeError(f"RAM1 returned before APP1 ready: {returned:08x}")
            time.sleep(0.01)
        raise TimeoutError("APP1 ready not observed; RUN state uncertain")

    def command(self, opcode, argument=0, timeout=5, service=None):
        if opcode not in (PING, STOP, WAD_PROBE) or not 0 <= argument < 0x100000000:
            raise ValueError("invalid APP1 command")
        if self.word(0) != MAGIC or self.word(2) != self.epoch or self.word(3) != READY:
            raise RuntimeError("APP1 is not ready in this epoch")
        if self.word(4) != self.sequence or self.word(7) != self.sequence:
            raise RuntimeError("APP1 previous command pending")
        if self.sequence == 0xFFFFFFFF:
            raise RuntimeError("APP1 sequence exhausted")
        self.write_word(5, opcode)
        self.write_word(6, argument)
        next_seq = self.sequence + 1
        self.write_word(4, next_seq)  # publish request last
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            ack = self.word(7)
            if ack == next_seq:
                self.sequence = ack
                if self.word(2) != self.epoch or self.word(10):
                    raise RuntimeError("APP1 reply epoch or error mismatch")
                if opcode == STOP and self.word(3) != STOPPED:
                    raise RuntimeError("APP1 STOP was not accepted")
                if opcode == PING and self.word(3) != READY:
                    raise RuntimeError("APP1 PING changed state")
                return self.word(8)
            if ack != self.sequence:
                raise RuntimeError("APP1 reply sequence mismatch")
            if service is not None:
                service()
            time.sleep(0.01)
        raise TimeoutError("APP1 reply not observed; command outcome uncertain")

    def stop(self, timeout=5):
        if self.command(STOP, timeout=timeout) != 0:
            raise RuntimeError("APP1 STOP result not zero")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = self.ram1.poll_run_return()
            if result is not None:
                if result != RETURN_OK:
                    raise RuntimeError(f"APP1 RUN returned {result:08x}")
                return result
            time.sleep(0.01)
        raise TimeoutError("APP1 stopped but RAM1 RUN return not acknowledged")
