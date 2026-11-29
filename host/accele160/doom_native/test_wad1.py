import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wad1 import BASE, CONTROL, DATA, DONE, MAGIC, PAGE, PENDING, VERSION, Wad1, fnv32
import wad1


class FakeRam:
    def __init__(self):
        self.page = CONTROL
        self.control = [0] * 256
        self.bar = bytearray(8192)
        self.data = bytearray(8192)

    def map_page(self, page):
        if self.page == DATA:
            self.data[:] = self.bar
        self.page = page
        if page == DATA:
            self.bar[:] = self.data

    def word(self, index):
        if self.page != CONTROL:
            raise AssertionError("control word read while data page mapped")
        return self.control[index]

    def write_word(self, index, value):
        if self.page != CONTROL:
            raise AssertionError("control word write while data page mapped")
        self.control[index] = value


class Wad1Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "doom.wad"
        self.payload = bytes(i % 251 for i in range(5000))
        self.path.write_bytes(self.payload)
        self.size_patch = mock.patch.object(wad1, "DOOM2_BYTES", len(self.payload))
        self.sha_patch = mock.patch.object(wad1, "DOOM2_SHA256",
                                           hashlib.sha256(self.payload).hexdigest())
        self.size_patch.start()
        self.sha_patch.start()
        self.addCleanup(self.size_patch.stop)
        self.addCleanup(self.sha_patch.stop)

    def request(self, ram, epoch=7, offset=0, length=PAGE):
        for index, value in enumerate((MAGIC, VERSION, epoch, 1, offset,
                                       length, 0, 0, 0, 0, PENDING)):
            ram.control[BASE + index] = value

    def test_checked_page_reply_and_idempotent_poll(self):
        ram = FakeRam()
        self.request(ram)
        with Wad1(ram, self.path, 7) as service:
            self.assertTrue(service.poll())
            self.assertFalse(service.poll())
            self.assertEqual(service.reads[0]["fnv32"],
                             f"0x{fnv32(self.payload[:PAGE]):08x}")
        self.assertEqual(ram.data[4096:8192], self.payload[:PAGE])
        self.assertEqual(ram.control[BASE + 6], 1)
        self.assertEqual(ram.control[BASE + 7], PAGE)
        self.assertEqual(ram.control[BASE + 8], fnv32(self.payload[:PAGE]))
        self.assertEqual(ram.control[BASE + 10], DONE)

    def test_out_of_bounds_request_does_not_publish_reply(self):
        ram = FakeRam()
        self.request(ram, offset=4500, length=PAGE)
        with Wad1(ram, self.path, 7) as service:
            with self.assertRaisesRegex(RuntimeError, "outside"):
                service.poll()
        self.assertEqual(ram.control[BASE + 6], 0)
        self.assertEqual(ram.data, bytes(8192))

    def test_stale_epoch_is_rejected(self):
        ram = FakeRam()
        self.request(ram, epoch=6)
        with Wad1(ram, self.path, 7) as service:
            with self.assertRaisesRegex(RuntimeError, "identity"):
                service.poll()
        self.assertEqual(ram.control[BASE + 6], 0)


if __name__ == "__main__":
    unittest.main()
