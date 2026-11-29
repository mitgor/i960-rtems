# Native next-ring paired gate, offline, 2026-11-16

The [machine receipt](receipt.json) is `PASS`. With the same bounded QEMU/i960 model, the v3 read-only image observed slot 3 and the 36-byte SCSI INQUIRY slot 4 but produced no new completion. Its slot 3 guest mirror was rejected. The v3 reply image generated the stock-matching repeated 1004-byte controller-info payload, status `01000000ecffffff`, slot clear and ODB2; the strict guest mirror accepted it. The Linux guest then submitted slot 4, whose dynamic 16-bit ID was parsed correctly. There was no fifth completion, and Linux requested error-recovery reset. The `myrs` probe did not finish.

The stock positive control mirrored the real slot 3 reply. In a negative run, one byte of the already populated guest output buffer was deliberately changed; the slot 3 mirror rejected it while the stock model still produced the same output and status. The [stock slot 4 ISP receipt](../accele160-stock-next-static-20261116/slot4-isp-boundary-receipt.json) shows a posted type-9 INQUIRY request IOCB with no response or status after 20 million model steps. No SCSI response is supplied by the bridge. The [tool manifest](tool-manifest.json) pins the relevant source and verifier hashes; binary hashes are in the machine receipt.

Recheck saved runs from the repository root with:

```sh
python3 rtems/accele160/emulator/qemu/verify_next_ring_pair.py \
  --observer-run artifacts/current/accele160-native-next-observer-v3-coupled-20261116 \
  --repeat-run artifacts/current/accele160-native-next-repeat-v3-coupled-20261116 \
  --stock-positive-run artifacts/current/accele160-stock-next-mirror-positive-v3-20261116 \
  --stock-negative-run artifacts/current/accele160-stock-next-mirror-prefill-negative-v2-20261116 \
  --stock-scsi-receipt artifacts/current/accele160-stock-next-static-20261116/slot4-isp-boundary-receipt.json \
  --emulator rtems/accele160/emulator/build/accele160-emu \
  --qemu /Users/mit/Library/Caches/i960/qemu-6.2.0/build/qemu-system-x86_64 \
  --observer-image artifacts/current/accele160-native-ring-next-observer-20261116/native-next-observer-v3-second-spare.bin \
  --repeat-image artifacts/current/accele160-native-ring-repeat-info-20261116/native-repeat-info-v3-second-spare.bin \
  --output artifacts/current/accele160-native-next-paired-gate-recheck/receipt.json
```

This is an exploratory offline model result. No card was flashed or tested at power-on. The image is not qualified for flashing.
