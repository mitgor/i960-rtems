# Minimum native RTEMS diagnostic package gate, offline

Two second-spare images are checked separately: the [passive marker](passive-package-frozen.json) and the [marker with opt-in host service](service-package-frozen.json). Both frozen package receipts are `PASS`. Each verifier run:

- checks the first spare's two saved stock reads and its own stock recovery image against SHA-256 `fadd2b0f6ed9bb88d7c846edd235e5e222cbe3a990b694115c5fa66170e7a816`, and the saved failed image against the external programmer read;
- checks the second spare's two stock reads against SHA-256 `0ca0f4b6dd08d2f71102c6dbb174dfd1b151bce53f943bc571f66a85c9d6e943`;
- recomposes the candidate byte for byte with [pack.py](../../../rtems/accele160/native_rom/pack.py) from that second-spare stock dump and the saved exact stage-two and RTEMS binaries;
- checks the 1 MiB image, firmware-only diff, unchanged card descriptor, x86 option ROM and reset block, then hashes the current source, build script, RTEMS source manifest and archived toolchain.

A [descriptor-mutation negative](negative-descriptor-receipt.json) also passes: the verifier accepts the unmodified passive image, then rejects the same image after one byte at `0xe0008` is changed. It emits no package receipt for the altered image. A [saved-evidence release gate](release-offline-gate.json) passes after the source/image freeze: the [v3 direct emulator receipt](../accele160-minimal-diagnostic-20261116/direct-emulator-v3.json) reports `SGT2`, `ENT0`, `ENT1`, `RTEM`, and scheduler `PASS` in order for both images; an old image lacks the new entry markers; and service valid/malformed direct runs have the expected distinct states. The release gate also checks the [fresh service/control coupled guest comparison](../accele160-minimal-diagnostic-20261116/coupled-pair-receipt.json): all four prior native output/status pairs match and slot 4 remains unanswered. Earlier [v1](release-offline-gate-v1.json), [v2](release-offline-gate-v2.json), and [v3](release-offline-gate-v3.json) release receipts are retained as superseded pre-final checks.

Re-run the package checks from the repository root with unique output paths:

```sh
python3 rtems/accele160/native_rom/verify_diagnostic_package.py \
  --candidate artifacts/current/accele160-minimal-diagnostic-20261116/native-passive-marker-second-spare.bin \
  --stage2 artifacts/current/accele160-minimal-diagnostic-20261116/passive-build-v1/stage2.bin \
  --rtems artifacts/current/accele160-minimal-diagnostic-20261116/passive-build-v1/rtems.bin \
  --source artifacts/current/accele160-minimal-diagnostic-20261116/Dockerfile.build \
  --source rtems/accele160/emulator/verify_minimal_diag_markers.py \
  --source rtems/accele160/emulator/qemu/verify_minimal_service_pair.py \
  --output /path/to/new-passive-package-receipt.json
python3 rtems/accele160/native_rom/verify_diagnostic_package.py \
  --candidate artifacts/current/accele160-minimal-diagnostic-20261116/native-service-marker-second-spare.bin \
  --stage2 artifacts/current/accele160-minimal-diagnostic-20261116/service-build-v1/stage2.bin \
  --rtems artifacts/current/accele160-minimal-diagnostic-20261116/service-build-v1/rtems.bin \
  --source artifacts/current/accele160-minimal-diagnostic-20261116/service-flags.env \
  --source rtems/accele160/emulator/verify_minimal_diag_markers.py \
  --source rtems/accele160/emulator/qemu/verify_minimal_service_pair.py \
  --output /path/to/new-service-package-receipt.json
python3 rtems/accele160/native_rom/verify_diagnostic_package_negative.py \
  --candidate artifacts/current/accele160-minimal-diagnostic-20261116/native-passive-marker-second-spare.bin \
  --stage2 artifacts/current/accele160-minimal-diagnostic-20261116/passive-build-v1/stage2.bin \
  --rtems artifacts/current/accele160-minimal-diagnostic-20261116/passive-build-v1/rtems.bin \
  --output /path/to/new-negative-descriptor-receipt.json
python3 rtems/accele160/native_rom/verify_diagnostic_release.py \
  --passive-image artifacts/current/accele160-minimal-diagnostic-20261116/native-passive-marker-second-spare.bin \
  --service-image artifacts/current/accele160-minimal-diagnostic-20261116/native-service-marker-second-spare.bin \
  --control-image artifacts/current/accele160-native-ring-repeat-info-20261116/native-repeat-info-v3-second-spare.bin \
  --passive-package artifacts/current/accele160-minimal-diagnostic-package-20261116/passive-package-frozen.json \
  --service-package artifacts/current/accele160-minimal-diagnostic-package-20261116/service-package-frozen.json \
  --direct-emulator artifacts/current/accele160-minimal-diagnostic-20261116/direct-emulator-v3.json \
  --service-valid artifacts/current/accele160-minimal-diagnostic-20261116/service-direct-valid.json \
  --service-invalid artifacts/current/accele160-minimal-diagnostic-20261116/service-direct-invalid-slot3.json \
  --service-coupled artifacts/current/accele160-minimal-diagnostic-20261116/coupled-pair-receipt.json \
  --coupled-tools artifacts/current/accele160-minimal-diagnostic-20261116/service-coupled-gate.json \
  --emulator rtems/accele160/emulator/build/accele160-emu \
  --qemu /Users/mit/Library/Caches/i960/qemu-6.2.0/build/qemu-system-x86_64 \
  --output /path/to/new-release-offline-gate.json
```

The package gate checks image identity, not whether an i960 executes the image. The [first spare's pre-beep failure audit](../../../docs/hardware/ACCELE160-POST-FAILURE-AUDIT.md) still governs physical interpretation. Its recovery file is the **first spare's own** stock dump; never program it onto the second spare. No card was accessed or flashed for these checks. Both images have `safe_to_flash: false`.
