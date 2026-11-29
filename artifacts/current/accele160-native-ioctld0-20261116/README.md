# Native fourth ROM reply, offline, 2026-11-16

The native RTEMS ROM handler now accepts the exact saved `0xd0` mailbox request after `0x01`, `0x11`, and `0x15`. The 128-byte response matches the stock emulator fixture byte for byte (SHA-256 `1d95c27f723ca58bd833bf6224c4eb5f23bb2a56113865febb0dc9c625fca276`). The direct [valid gate](direct-valid.json) completed all four requests. The [malformed gate](direct-invalid.json) rejected a 127-byte fourth request without a DMA response or completion doorbell.

The packed [second-spare image](native-four-replies-second-spare.bin) has SHA-256 `7edd77dd64ae1188128586a34a3d1dcb5b5d139bf1a339f1b45008770eb6f1a0`. Its pack receipt keeps the stock reset/x86/descriptor regions and marks `safe_to_flash: false`. This image was exercised in the [coupled QEMU gate](../accele160-native-ioctld0-coupled-15s-20261116/README.md).

The `0xd0` bytes come from stock firmware under synthetic absent-device ISP statuses and forced interrupt vectors. The physical card has not been tested with this image, and the earlier pre-beep hang remains unexplained. Do not flash it on the basis of this offline result.
