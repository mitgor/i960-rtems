import pathlib
import sys
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from audit_stock_writer import ANCHORS, audit  # noqa: E402


class StockWriterAuditTests(unittest.TestCase):
    def test_both_stock_images_have_same_writer(self):
        for name in ("accele160-guarded-20261016",
                     "accele160-second-spare-20261026"):
            image = (ROOT / "artifacts/current" / name /
                     "rawflash-0/data.bin").read_bytes()
            result = audit(image)
            self.assertEqual(result["board_control_program_bit"], 3)
            self.assertEqual(len(result["anchors"]), len(ANCHORS))

    def test_unknown_image_or_changed_anchor_rejected(self):
        image = bytearray((ROOT / "artifacts/current/accele160-guarded-20261016/"
                           "rawflash-0/data.bin").read_bytes())
        image[0x40000] ^= 1
        with self.assertRaises(ValueError):
            audit(image)
        original = bytes((ROOT / "artifacts/current/accele160-guarded-20261016/"
                          "rawflash-0/data.bin").read_bytes())
        bad = dict(ANCHORS)
        bad["gate_set_bit3"] = (0xC0055424, "00000000")
        with mock.patch("audit_stock_writer.ANCHORS", bad):
            with self.assertRaisesRegex(ValueError, "gate_set_bit3"):
                audit(original)


if __name__ == "__main__":
    unittest.main()
