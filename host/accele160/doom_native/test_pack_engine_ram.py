import hashlib
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pack_engine_ram import ENGINE_BASE, CACHED_ENGINE_BASE, rebase


class RebaseTest(unittest.TestCase):
    def fixture(self):
        template = bytearray(64)
        struct.pack_into("<I", template, 4, 32)
        struct.pack_into("<I", template, 28, 80)
        sites = struct.pack("<2I", 4, 28)
        manifest = {
            "card_profile": "accele160", "persistent_play": True,
            "pingpong": True, "linker_match": True,
            "template_sha256": hashlib.sha256(template).hexdigest(),
            "metadata_sha256": hashlib.sha256(sites).hexdigest(),
            "memory_bytes": 128, "entry": 16, "file_bytes": 64,
            "relocations": [4, 28],
        }
        return bytes(template), sites, manifest

    def test_exact_relocation_and_entry(self):
        template, sites, manifest = self.fixture()
        image, record = rebase(template, sites, manifest)
        self.assertEqual(struct.unpack_from("<I", image, 4)[0], ENGINE_BASE + 32)
        self.assertEqual(struct.unpack_from("<I", image, 28)[0], ENGINE_BASE + 80)
        self.assertEqual(record["entry_address"], f"0x{ENGINE_BASE + 16:08x}")
        self.assertEqual(record["relocation_count"], 2)
        self.assertEqual(record["source_wad_profile"], "freedoom1")
        manifest["doom2"] = True
        self.assertEqual(rebase(template, sites, manifest)[1]["source_wad_profile"],
                         "doom2")

    def test_bad_site_and_target_rejected(self):
        template, sites, manifest = self.fixture()
        bad = dict(manifest, relocations=[4, 60])
        with self.assertRaisesRegex(ValueError, "metadata mismatch"):
            rebase(template, sites, bad)
        damaged = bytearray(template)
        struct.pack_into("<I", damaged, 4, 129)
        bad = dict(manifest, template_sha256=hashlib.sha256(damaged).hexdigest())
        with self.assertRaisesRegex(ValueError, "target outside"):
            rebase(bytes(damaged), sites, bad)

    def test_cached_upper_destination(self):
        template, sites, manifest = self.fixture()
        image, record = rebase(template, sites, manifest,
                               destination=CACHED_ENGINE_BASE)
        self.assertEqual(struct.unpack_from("<I", image, 4)[0],
                         CACHED_ENGINE_BASE + 32)
        self.assertEqual(record["entry_address"],
                         f"0x{CACHED_ENGINE_BASE + 16:08x}")
        with self.assertRaisesRegex(ValueError, "reserved memory"):
            rebase(template, sites, manifest, destination=0xC0800000)

    def test_unoptimized_mode_rejected(self):
        template, sites, manifest = self.fixture()
        manifest["persistent_play"] = False
        with self.assertRaisesRegex(ValueError, "identity or mode"):
            rebase(template, sites, manifest)


if __name__ == "__main__":
    unittest.main()
