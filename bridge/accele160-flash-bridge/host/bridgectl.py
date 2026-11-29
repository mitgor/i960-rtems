#!/usr/bin/env python3
"""Management client for the AcceleRAID 160 flash bridge (Linux spidev, SPI mode 0, <= 4 MHz).

  bridgectl.py status
  bridgectl.py load IMAGE.bin      # load, full readback compare, on-board CRC scan, set tag
  bridgectl.py arm                 # only succeeds if on-board CRC == expected CRC
  bridgectl.py disarm | fault-clear | mon-on | mon-off | trace | config [emu] [wrok]

Untested against hardware: written from the protocol in DESIGN.md section 7.
"""
import argparse, hashlib, sys, time, zlib

SIZE = 1 << 20
CHUNK = 2048
STATES = {0: "INVALID", 1: "LOAD", 2: "CRC", 3: "VERIFIED", 4: "ARMED", 7: "FAULT"}
CSTATES = {0: "ARRAY", 1: "ID", 2: "STATUS", 3: "PGM_SETUP", 4: "ERASE_SETUP", 5: "LOCK_SETUP"}
TRACE = {1: "WRITE", 2: "RP#_LOW", 3: "RP#_HIGH", 4: "CARD_PWR_GOOD", 5: "CARD_PWR_LOST", 6: "FIRST_READ"}
TICK_S = 64 / 50e6            # trace timestamp unit (50 MHz oscillator)


class Bridge:
    def __init__(self, bus, dev, hz):
        import spidev
        self.spi = spidev.SpiDev()
        self.spi.open(bus, dev)
        self.spi.mode = 0
        self.spi.max_speed_hz = hz

    def xfer(self, data):
        return bytes(self.spi.xfer2(list(data)))

    def cmd(self, c):
        self.xfer([0x04, c])

    def status(self):
        r = self.xfer([0x01] + [0] * 56)[1:]
        if r[0] != 0xB1:
            raise RuntimeError("no bridge answer (id byte %02x)" % r[0])
        f = r[2]
        return dict(
            state=STATES.get(r[1] & 7, "?"), cstate=CSTATES.get((r[1] >> 4) & 7, "?"),
            mode="SRAM" if f & 1 else "STOCK", allow=bool(f & 2), card_power=bool(f & 4),
            connected=bool(f & 8), crc_valid=bool(f & 16), crc_match=bool(f & 32),
            trace_overflow=bool(f & 64), monitor=bool(f & 128),
            fault=r[3] & 15, cmd_err=r[3] >> 4,
            crc=int.from_bytes(r[4:8], "big"), crc_expect=int.from_bytes(r[8:12], "big"),
            trace_count=int.from_bytes(r[12:14], "big"), emu=bool(r[14] & 1), wr_ok=bool(r[14] & 2),
            sr=r[15], reads=int.from_bytes(r[16:20], "big"), writes=int.from_bytes(r[20:24], "big"),
            tag=r[24:56].hex())

    def write_mem(self, addr, data):
        for off in range(0, len(data), CHUNK):
            a = addr + off
            self.xfer(bytes([0x02, a >> 16 & 0xFF, a >> 8 & 0xFF, a & 0xFF]) + data[off:off + CHUNK])

    def read_mem(self, addr, n):
        out = bytearray()
        for off in range(0, n, CHUNK):
            a, k = addr + off, min(CHUNK, n - off)
            out += self.xfer(bytes([0x03, a >> 16 & 0xFF, a >> 8 & 0xFF, a & 0xFF, 0]) + bytes(k))[5:]
        return bytes(out)

    def load(self, img):
        if len(img) != SIZE:
            raise SystemExit("image must be exactly %d bytes" % SIZE)
        sha, crc = hashlib.sha256(img).digest(), zlib.crc32(img)
        self.cmd(0x09)
        self.cmd(0x01)
        if self.status()["state"] != "LOAD":
            raise SystemExit("bridge refused LOAD: %r" % self.status())
        self.write_mem(0, img)
        back = self.read_mem(0, SIZE)
        if back != img:
            bad = next(i for i in range(SIZE) if back[i] != img[i])
            raise SystemExit("readback mismatch, first at 0x%05x" % bad)
        self.cmd(0x02)
        for _ in range(100):
            time.sleep(0.05)
            st = self.status()
            if st["state"] != "CRC":
                break
        if st["state"] != "VERIFIED" or st["crc"] != crc:
            raise SystemExit("on-board CRC %08x != %08x (%s)" % (st["crc"], crc, st["state"]))
        self.xfer(bytes([0x05]) + crc.to_bytes(4, "big"))
        self.xfer(bytes([0x08]) + sha)
        print("loaded + verified  sha256=%s  crc32=%08x" % (sha.hex(), crc))

    def trace(self):
        n = self.status()["trace_count"]
        for _ in range(n):
            e = int.from_bytes(self.xfer([0x06] + [0] * 8)[1:], "big")
            t = (e & 0xFFFFFFFF) * TICK_S
            print("%12.6f s  %-14s addr=%05x data=%02x" %
                  (t, TRACE.get(e >> 60, "?"), e >> 40 & 0xFFFFF, e >> 32 & 0xFF))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bus", type=int, default=0)
    ap.add_argument("--dev", type=int, default=0)
    ap.add_argument("--hz", type=int, default=2_000_000)
    ap.add_argument("action")
    ap.add_argument("args", nargs="*")
    a = ap.parse_args()
    b = Bridge(a.bus, a.dev, a.hz)
    if a.action == "status":
        for k, v in b.status().items():
            print("%-15s %s" % (k, ("%08x" % v) if k.startswith("crc") and isinstance(v, int) and not isinstance(v, bool) else v))
    elif a.action == "load":
        b.load(open(a.args[0], "rb").read())
    elif a.action == "arm":
        b.cmd(0x09); b.cmd(0x03)
        st = b.status()
        print("state:", st["state"], "tag:", st["tag"])
        sys.exit(0 if st["state"] == "ARMED" else 1)
    elif a.action == "disarm":
        b.cmd(0x04); print(b.status()["state"])
    elif a.action == "fault-clear":
        b.cmd(0x08); print(b.status()["state"])
    elif a.action in ("mon-on", "mon-off"):
        b.cmd(0x06 if a.action == "mon-on" else 0x07)
    elif a.action == "config":
        b.xfer([0x07, ("emu" in a.args) | ("wrok" in a.args) << 1])
    elif a.action == "trace":
        b.trace()
    else:
        ap.error("unknown action")


if __name__ == "__main__":
    main()
