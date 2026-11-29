import unittest

from manifest import CHUNK_BYTES, MAX_BYTES, LOAD_ADDRESS, describe


class ManifestTest(unittest.TestCase):
    def test_small_payload_and_entry(self):
        image = bytes(range(256)) * 16
        result = describe(image, 12)
        self.assertEqual(result["entry_address"], f"0x{LOAD_ADDRESS + 12:08x}")
        self.assertEqual(result["sha256"],
                         "c8f5d0341d54d951a71b136e6e2afcb14d11ed8489a7ae126a8fee0df6ecf193")
        self.assertEqual(len(result["chunks_fnv32"]), 1)

    def test_rejects_out_of_range_geometry(self):
        image = bytes(CHUNK_BYTES)
        for payload, entry in ((b"", 0), (image[:-1], 0),
                               (bytes(MAX_BYTES + CHUNK_BYTES), 0),
                               (image, len(image)), (image, 2), (image, -4)):
            with self.subTest(length=len(payload), entry=entry):
                with self.assertRaises(ValueError):
                    describe(payload, entry)


if __name__ == "__main__":
    unittest.main()
