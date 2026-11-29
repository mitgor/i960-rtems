import json
from pathlib import Path
import shutil
import tempfile
import unittest

from preflight import SECOND_SPARE_STOCK_SHA, verify_pair

ROOT = Path(__file__).resolve().parents[3]
CAPTURE = ROOT / "artifacts/current/accele160-guarded-20261016"
CANDIDATE = ROOT / "artifacts/current/accele160-native-rom-20261020/native-rom-prototype.bin"
SPARE = ROOT / "artifacts/current/accele160-spare-rom-20261025"
SECOND_SPARE = ROOT / "artifacts/current/accele160-second-spare-20261026"
PCI_RELEASE = ROOT / "artifacts/current/accele160-pci-release-20261117"
SLOT5_LIVE = ROOT / "artifacts/current/accele160-pci-release-live-20261119"
SLOT5_CANDIDATE = ROOT / "artifacts/current/accele160-slot5-live-candidate-20261119/native-passive-pci-release-slot5-10112502260.bin"
RESTORED_SLOT5 = ROOT / "artifacts/current/accele160-restored-return-20261120"
RESTORED_CANDIDATE = ROOT / "artifacts/current/accele160-restored-first-spare-updater-20261120/native-updater-first-spare-slot5.bin"
RAM_LOADER = ROOT / "artifacts/current/accele160-ram-loader-20261120"
LIVE_WRITER = ROOT / "artifacts/current/accele160-live-stock-20261120-48e3bca2"


class PreflightTest(unittest.TestCase):
    def test_original_stock_pair_meets_capture_contract(self):
        a, b = (CAPTURE / "rawflash-0", CAPTURE / "rawflash-1")
        boot = json.loads((a / "request.json").read_text())["boot_id"]
        receipt = verify_pair(CANDIDATE.read_bytes(), (a, b), "0000:37:09.1", boot)
        self.assertEqual(receipt["stock_sha256"],
                         "0a951782a7ccd1855746ffeb3a1b64563287bc56e0dce77d63b79c71ec3b502a")
        self.assertFalse(receipt["flashimage_issued"])

    def test_rejects_stale_boot_and_tampered_image(self):
        a, b = (CAPTURE / "rawflash-0", CAPTURE / "rawflash-1")
        candidate = CANDIDATE.read_bytes()
        with self.assertRaisesRegex(ValueError, "read 0"):
            verify_pair(candidate, (a, b), "0000:37:09.1", "different-boot")
        changed = bytearray(candidate)
        changed[0x47020] ^= 1
        with self.assertRaisesRegex(ValueError, "candidate identity"):
            verify_pair(bytes(changed), (a, b), "0000:37:09.1",
                        json.loads((a / "request.json").read_text())["boot_id"])

    def test_spare_pair_and_candidate(self):
        a, b = SPARE / "rawflash-0", SPARE / "rawflash-1"
        boot = json.loads((a / "request.json").read_text())["boot_id"]
        receipt = verify_pair((SPARE / "native-rom-spare-prototype.bin").read_bytes(),
                              (a, b), "0000:37:04.1", boot)
        self.assertEqual(receipt["stock_sha256"],
                         "fadd2b0f6ed9bb88d7c846edd235e5e222cbe3a990b694115c5fa66170e7a816")
        self.assertFalse(receipt["flashimage_issued"])

    def test_second_spare_pair_and_romless_candidate(self):
        a, b = SECOND_SPARE / "rawflash-0", SECOND_SPARE / "rawflash-1"
        boot = json.loads((a / "request.json").read_text())["boot_id"]
        receipt = verify_pair(
            (SECOND_SPARE / "native-rom-second-spare-no-x86-rom.bin").read_bytes(),
            (a, b), "0000:37:04.1", boot)
        self.assertEqual(receipt["stock_sha256"],
                         "0ca0f4b6dd08d2f71102c6dbb174dfd1b151bce53f943bc571f66a85c9d6e943")
        self.assertEqual(receipt["candidate_sha256"],
                         "33f7a5585c41850690ee0fa05a56382c626e75cd17c8e5185a764f57f741f221")
        self.assertFalse(receipt["flashimage_issued"])

    def test_second_spare_pair_and_pci_release_candidate(self):
        a, b = SECOND_SPARE / "rawflash-0", SECOND_SPARE / "rawflash-1"
        boot = json.loads((a / "request.json").read_text())["boot_id"]
        image = (PCI_RELEASE / "native-passive-pci-release-second-spare.bin").read_bytes()
        receipt = verify_pair(image, (a, b), "0000:37:04.1", boot)
        self.assertEqual(receipt["stock_sha256"],
                         "0ca0f4b6dd08d2f71102c6dbb174dfd1b151bce53f943bc571f66a85c9d6e943")
        self.assertEqual(receipt["candidate_sha256"],
                         "a29ed071522e8f34b6e0d6d18b8e7c5a57d9f1ae149a60bedc1aad0d2b02d8b3")
        with self.assertRaisesRegex(ValueError, "read 0"):
            verify_pair(image, (SPARE / "rawflash-0", SPARE / "rawflash-1"),
                        "0000:37:04.1", boot)

    def test_second_spare_moved_to_slot_five(self):
        image = (PCI_RELEASE / "native-passive-pci-release-second-spare.bin").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            reads = []
            for index in range(2):
                source = SECOND_SPARE / f"rawflash-{index}"
                dest = Path(tmp) / f"rawflash-{index}"
                shutil.copytree(source, dest)
                for name in ("request.json", "result.json"):
                    path = dest / name
                    record = json.loads(path.read_text())
                    peer = {"bdf": "0000:37:04.1", "profile": "accele160",
                            "present": False, "ids": None, "driver": None}
                    if name == "request.json":
                        record["card"]["bdf"] = "0000:37:09.1"
                        record["original_card"] = peer
                    else:
                        record["card_after"]["bdf"] = "0000:37:09.1"
                        record["original_after"] = peer
                    path.write_text(json.dumps(record))
                reads.append(dest)
            boot = json.loads((reads[0] / "request.json").read_text())["boot_id"]
            receipt = verify_pair(image, reads, "0000:37:09.1", boot)
            self.assertEqual(receipt["stock_sha256"],
                             "0ca0f4b6dd08d2f71102c6dbb174dfd1b151bce53f943bc571f66a85c9d6e943")

    def test_live_slot_five_card_uses_its_own_descriptor(self):
        reads = (SLOT5_LIVE / "slot5-stock-read-0",
                 SLOT5_LIVE / "slot5-stock-read-1")
        boot = json.loads((reads[0] / "request.json").read_text())["boot_id"]
        receipt = verify_pair(SLOT5_CANDIDATE.read_bytes(), reads,
                              "0000:37:09.1", boot)
        self.assertEqual(receipt["stock_sha256"],
                         "1ee91ea1c172069dd0c98ec68fdf7ebae45e7477466f90b94e36e160f20f3f65")
        self.assertEqual(receipt["candidate_sha256"],
                         "4cdfbf29ea7fddb8b667bc3eddd7efa43e95d160df4fcbd51070a974c00edc5b")

    def test_restored_first_spare_in_slot_five_uses_its_exact_stock_read(self):
        reads = (RESTORED_SLOT5 / "read-0", RESTORED_SLOT5 / "read-1")
        boot = json.loads((reads[0] / "request.json").read_text())["boot_id"]
        receipt = verify_pair(RESTORED_CANDIDATE.read_bytes(), reads,
                              "0000:37:09.1", boot)
        self.assertEqual(receipt["stock_sha256"],
                         "fadd2b0f6ed9bb88d7c846edd235e5e222cbe3a990b694115c5fa66170e7a816")
        with self.assertRaisesRegex(ValueError, "read 0"):
            verify_pair(RESTORED_CANDIDATE.read_bytes(),
                        (SLOT5_LIVE / "slot5-stock-read-0", SLOT5_LIVE / "slot5-stock-read-1"),
                        "0000:37:09.1", boot)

    def test_ram_loader_original_card_pair_is_pinned(self):
        reads = (CAPTURE / "rawflash-0", CAPTURE / "rawflash-1")
        boot = json.loads((reads[0] / "request.json").read_text())["boot_id"]
        image = (RAM_LOADER / "native-ram-loader-original.bin").read_bytes()
        receipt = verify_pair(image, reads, "0000:37:09.1", boot)
        self.assertEqual(receipt["candidate_sha256"],
                         "44ee92f0cd7280dfd52a416a733c39513242aa98f54124f16c30a1b3c101b19e")
        with self.assertRaisesRegex(ValueError, "read 0"):
            verify_pair(image, (SLOT5_LIVE / "slot5-stock-read-0",
                                SLOT5_LIVE / "slot5-stock-read-1"),
                        "0000:37:09.1", boot)

    def test_ram_loader_second_spare_pair_is_pinned_for_slot_five(self):
        image = (RAM_LOADER / "native-ram-loader-second.bin").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            reads = []
            for index in range(2):
                source = SECOND_SPARE / f"rawflash-{index}"
                dest = Path(tmp) / f"rawflash-{index}"
                shutil.copytree(source, dest)
                for name in ("request.json", "result.json"):
                    path = dest / name
                    record = json.loads(path.read_text())
                    peer = {"bdf": "0000:37:04.1", "profile": "accele160",
                            "present": False, "ids": None, "driver": None}
                    if name == "request.json":
                        record["card"]["bdf"] = "0000:37:09.1"
                        record["original_card"] = peer
                    else:
                        record["card_after"]["bdf"] = "0000:37:09.1"
                        record["original_after"] = peer
                    path.write_text(json.dumps(record))
                reads.append(dest)
            boot = json.loads((reads[0] / "request.json").read_text())["boot_id"]
            receipt = verify_pair(image, reads, "0000:37:09.1", boot)
            self.assertEqual(receipt["candidate_sha256"],
                             "461076e18d2c2ae2583f8b3ffbd7f92e2524ed01b60c2519ce50eeac5f37f4b3")

    def test_live_second_spare_writer_pair_is_pinned_to_this_boot(self):
        reads = (LIVE_WRITER / "read0", LIVE_WRITER / "read1")
        boot = json.loads((reads[0] / "request.json").read_text())["boot_id"]
        image = (LIVE_WRITER / "writer-candidate-unqualified.bin").read_bytes()
        receipt = verify_pair(image, reads, "0000:37:09.1", boot)
        self.assertEqual(receipt["candidate_sha256"],
                         "50a4d7da197fa2beb2b9f7836f2c06237822ef03c0aee2b9034f2e2a0c79ca64")
        self.assertEqual(receipt["stock_sha256"], SECOND_SPARE_STOCK_SHA)
        self.assertFalse(receipt["flashimage_issued"])


if __name__ == "__main__":
    unittest.main()
