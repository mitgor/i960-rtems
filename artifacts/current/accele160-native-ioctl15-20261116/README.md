# Native first three ROM replies, offline, 2026-11-16

This opt-in image adds `ACCELE160_EMULATOR_IOCTL15=1` to the prior native
mailbox, composer, and DMA1 flags. The [stock fixture](../accele160-stock-ioctl11-20261116/ioctl15-fixture.json)
records a 64-byte `0x15` request and response from two matching exploratory
stock/QEMU replays. The response has seven nonzero bytes at offsets `0x04`,
`0x08`, `0x18`, `0x1a`, `0x1f`, `0x24`, and `0x25`. Their physical meanings and
stability remain unknown.

The [second-spare image](native-three-replies-second-spare.bin) is SHA-256
`9b11459ce81e6562a3830051b4c29a532280ab56528089b1e5a67208bd0f46c3`.
It was **not flashed**. The [packer receipt](pack-receipt.json)
preserves the stock x86 ROM, descriptor, reset block, and all bytes outside
the main firmware region. The cross-build is saved in [build.log](build.log).

The [valid direct gate](ioctl15-valid.json) handled all three exact requests,
matched the 64-byte `0x15` output to SHA-256
`e689c461818280041fc66e1a6c232210e9a708652df996b6d04692036717825a`,
and verified the outbound MU completion. The
[malformed-length gate](ioctl15-bad-length.json) changed the third output
length to 63 bytes. It left completed count at two, published no new DMA
output or outbound doorbell, and did not retry the rejected mailbox.
The [simultaneous QEMU gate](../accele160-native-ioctl15-coupled-20261116/README.md)
shows the x86 ROM consuming all three replies and submitting `0xd0` next.

The i960 reset selector, flash and host-memory mappings, DMA engine, and
interrupt sources are exploratory emulator models. The first spare's
physical pre-beep POST failure remains unexplained. This image is **not
flash-qualified**.
