import os
from pathlib import Path
import struct
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_ram_payload import DEFAULT, MAGIC as RAM_MAGIC, Ram1, VERSION as RAM_VERSION
from app1 import App1, BASE, MAGIC, PING, PING_XOR, READY, RETURN_OK, STOPPED, VERSION


class App1Test(unittest.TestCase):
    def backing(self):
        config = tempfile.TemporaryFile()
        config.truncate(256)
        os.pwrite(config.fileno(), bytes.fromhex("69105000"), 0)
        os.pwrite(config.fileno(), struct.pack("<I", DEFAULT), 0x44)
        resource = tempfile.TemporaryFile()
        resource.truncate(8192)
        os.pwrite(resource.fileno(), struct.pack("<I", RAM_MAGIC), 4096)
        os.pwrite(resource.fileno(), struct.pack("<I", RAM_VERSION), 4096 + 40)
        return config, resource

    def fake_open(self, config, resource):
        real_open = os.open
        def open_path(path, flags, *args, **kwargs):
            name = str(path)
            if name.endswith("/config"):
                return os.dup(config.fileno())
            if name.endswith("/resource0"):
                return os.dup(resource.fileno())
            return real_open(path, flags, *args, **kwargs)
        return open_path

    def test_ping_and_clean_stop_while_run_ack_is_pending(self):
        config, resource = self.backing()
        with config, resource, mock.patch.object(os, "open",
                                                 side_effect=self.fake_open(config, resource)):
            with Ram1() as link:
                link.write_word(8, 2)  # Model a sealed image.
                app = App1(link, 0x12345678)
                app.prepare()
                link.start_run()
                failures = []
                def card():
                    try:
                        deadline = time.monotonic() + 2
                        while link.word(1) != 1 and time.monotonic() < deadline:
                            time.sleep(0.001)
                        link.write_word(BASE + 1, VERSION)
                        link.write_word(BASE + 11, 0xC06E0040)
                        link.write_word(BASE + 3, READY)
                        link.write_word(BASE + 0, MAGIC)
                        seq = 0
                        while seq < 2 and time.monotonic() < deadline:
                            incoming = link.word(BASE + 4)
                            if incoming != seq:
                                opcode = link.word(BASE + 5)
                                argument = link.word(BASE + 6)
                                link.write_word(BASE + 8,
                                                argument ^ PING_XOR if opcode == PING else 0)
                                if opcode != PING:
                                    link.write_word(BASE + 3, STOPPED)
                                link.write_word(BASE + 7, incoming)
                                seq = incoming
                            time.sleep(0.001)
                        link.write_word(12, RETURN_OK)
                        link.write_word(8, 3)
                        link.write_word(2, 1)
                    except BaseException as exc:
                        failures.append(exc)
                worker = threading.Thread(target=card)
                worker.start()
                app.wait_ready(timeout=2)
                self.assertIsNone(link.poll_run_return())
                self.assertEqual(app.command(PING, 0x100, timeout=2), 0x100 ^ PING_XOR)
                self.assertEqual(app.stop(timeout=2), RETURN_OK)
                worker.join(2)
                self.assertFalse(worker.is_alive())
                self.assertEqual(failures, [])
            self.assertEqual(struct.unpack("<I", os.pread(config.fileno(), 4, 0x44))[0],
                             DEFAULT)

    def test_stale_epoch_fails_closed(self):
        config, resource = self.backing()
        with config, resource, mock.patch.object(os, "open",
                                                 side_effect=self.fake_open(config, resource)):
            with Ram1() as link:
                link.write_word(8, 2)
                app = App1(link, 55)
                app.prepare()
                link.start_run()
                link.write_word(BASE + 0, MAGIC)
                link.write_word(BASE + 1, VERSION)
                link.write_word(BASE + 11, 0xC06E0040)
                link.write_word(BASE + 2, 54)
                link.write_word(BASE + 3, READY)
                with self.assertRaisesRegex(RuntimeError, "epoch mismatch"):
                    app.wait_ready(timeout=0.1)


if __name__ == "__main__":
    unittest.main()
