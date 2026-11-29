# Native fifth ROM reply, offline, 2026-11-16

The native RTEMS mailbox handler now accepts the saved fifth `IOCTL 0x2d` request after `0x01`, `0x11`, `0x15`, and `0xd0`. The stock `0x2d` response is exactly the first 512 bytes of the card-specific XLYM flash descriptor at offset `0xe0000`. Two stock replays yielded the same request and response hashes. The composer reads the descriptor from the packed image, checks the `XLYM` signature, and copies those 512 bytes; it does not embed the second spare's serial or other descriptor fields as a constant.

The [valid direct gate](direct-valid.json) completed all five exact requests and checked the fifth response byte for byte. The [invalid gate](direct-invalid-511.json) changed the fifth transfer length to 511 and confirmed rejection without an output DMA write, completion doorbell, or repeated processing. The host C parser/composer test passed with address and length mutations under ASan/UBSan; 17 native-ROM Python tests passed.

The [packed second-spare image](native-five-replies-second-spare.bin) has SHA-256 `6432d1ff7647d74ff2e4b12fb8d3d40c7323bd5eff618c80be290206338a8f4e`. The [pack receipt](pack.log) confirms stock reset block, x86 ROM, and descriptor are unchanged; its `safe_to_flash` field is false. The i960 RTEMS payload SHA-256 is `ca591e57489049d5d4165bfd807ce15cd83a84e81128e43e3bfc7e169a04667f`. A [source manifest](source-manifest.json) pins the local native-ROM source file hashes; the preserved toolchain and RTEMS dependencies are recorded in the [offline build](../accele160-offline-build-20261115/README.md).

All tests are offline in an exploratory i960/QEMU model with synthetic stock ISP responses. No physical card was tested; the earlier pre-beep hang remains unexplained. This image is not a flash candidate.
