import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_ram_payload import DEFAULT, MAGIC, Ram1, VERSION, decode_engine_stage


class Ram1HostTest(unittest.TestCase):
    def test_engine_stage_requires_success_marker_and_geometry(self):
        self.assertEqual(decode_engine_stage(0x9601A101,
                         [0x31475453, 0x12345678, 435656, 819856])["file_bytes"],
                         435656)
        with self.assertRaisesRegex(RuntimeError, "staging proof"):
            decode_engine_stage(0x9601A102,
                                [0x31475453, 0x12345678, 435656, 819856])

    def backing(self, service=True):
        config = tempfile.TemporaryFile()
        config.truncate(256)
        config.seek(0)
        config.write(bytes.fromhex("69105000"))
        config.seek(0x44)
        config.write(struct.pack("<I", DEFAULT))
        config.flush()
        resource = tempfile.TemporaryFile()
        resource.truncate(8192)
        if service:
            resource.seek(4096)
            resource.write(struct.pack("<I", MAGIC))
            resource.seek(4096 + 40)
            resource.write(struct.pack("<I", VERSION))
            resource.flush()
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

    def test_missing_service_restores_config_without_bar_write(self):
        config, resource = self.backing(service=False)
        with config, resource, mock.patch.object(os, "open",
                                                 side_effect=self.fake_open(config, resource)):
            with self.assertRaisesRegex(RuntimeError, "RAM1 service absent"):
                with Ram1():
                    self.fail("missing service must not enter")
            self.assertEqual(struct.unpack("<I", os.pread(config.fileno(), 4, 0x44))[0],
                             DEFAULT)
            self.assertEqual(os.pread(resource.fileno(), 8192, 0),
                             bytes(8192))

    def test_pending_command_times_out_and_cannot_restart(self):
        config, resource = self.backing()
        with config, resource, mock.patch.object(os, "open",
                                                 side_effect=self.fake_open(config, resource)):
            with Ram1() as link:
                with self.assertRaises(TimeoutError):
                    link.command(1, length=4096, timeout=0)
            self.assertEqual(struct.unpack("<I", os.pread(config.fileno(), 4, 0x44))[0],
                             DEFAULT)
            with self.assertRaisesRegex(RuntimeError, "not idle"):
                with Ram1():
                    self.fail("pending session must not be resumed")

    def test_persistent_run_is_pending_until_payload_returns(self):
        config, resource = self.backing()
        with config, resource, mock.patch.object(os, "open",
                                                 side_effect=self.fake_open(config, resource)):
            with Ram1() as link:
                with self.assertRaisesRegex(RuntimeError, "not sealed"):
                    link.start_run()
                link.write_word(8, 2)  # Emulate successful SEAL.
                self.assertEqual(link.start_run(), 1)
                self.assertEqual(link.word(3), 4)
                self.assertIsNone(link.poll_run_return())
                with self.assertRaisesRegex(RuntimeError, "already pending"):
                    link.start_run()
                link.write_word(12, 0x9601ABCD)
                link.write_word(8, 3)
                link.write_word(2, 1)  # Resident service ACKs only on return.
                self.assertEqual(link.poll_run_return(), 0x9601ABCD)
            self.assertEqual(struct.unpack("<I", os.pread(config.fileno(), 4, 0x44))[0],
                             DEFAULT)


if __name__ == "__main__":
    unittest.main()
