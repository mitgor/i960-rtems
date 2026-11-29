# Repeated stock ROM reply capture, 2026-11-16

A second local stock i960/QEMU replay used the same explicitly synthetic
absent-device ISP statuses and forced interrupt sources as the earlier
[byte capture](../accele160-stock-ioctl11-20261116/README.md). Its opt-in
[QEMU byte trace](stock-qemu.log) produced identical complete replies for
IOCTLs `0x01`, `0x11`, `0x15`, and `0xd0`. In particular, the 64-byte
[`0x15` reply](stock-ioctl-15.bin) again has SHA-256
`e689c461818280041fc66e1a6c232210e9a708652df996b6d04692036717825a`.
The matching bytes show repeatability under this emulator schedule; they
do not establish the physical card's response or the meaning of its fields.
