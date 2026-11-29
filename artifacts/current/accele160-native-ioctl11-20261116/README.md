# Native first two ROM replies, offline, 2026-11-16

The opt-in image enables `ACCELE160_EMULATOR_IOCTL11=1` on top of the
previous native mailbox, composer, and DMA1 flags. The
[1 MiB second-spare image](native-two-replies-second-spare.bin) is SHA-256
`135334f386c78dd7690324d669b3177d3dc8f207bae99e3c129bf2ef9b98a3c1`.
It was **not flashed**. The packer preserved the stock x86 ROM, descriptor,
reset block, and all bytes outside the main firmware region. The
[packer receipt](pack-receipt.json) and exact-source [rebuild](build-v2.log)
record the same 19,424-byte RTEMS payload SHA-256
`6d1b1de3626c3b2836ddfd93649e311ef7eee8722085dc4509fa4e96e0f4c508`.

After the first `0x01` completion, this image accepts only the saved
`0x11` request shape and output address `0x9f3e0`. It composes the measured
128-byte sparse reply, transfers it through the bounded emulator DMA1
descriptor, and publishes zero residual and MU doorbell bit 0. A `REQ2`
report tracks completed count and last IOCTL. The [direct valid gate](ioctl11-valid.json)
read all 128 output bytes, matched the stock fixture SHA-256
`67dc9bba5de17ef407a77f5e3382a7d89fcc4e7f7b4f287d7e682baece59ff32`,
and verified the outbound MU values.

The [malformed-length gate](ioctl11-bad-length.json) changed the second
transfer from 128 to 127 bytes. The firmware rejected it, left completed
count at one, published no second outbound doorbell or DMA output, and did
not repeatedly process the same posted mailbox. Host C parser/composer
tests passed with sanitizers; the 17 native Python tests and cross-build
passed. The [simultaneous QEMU gate](../accele160-native-ioctl11-coupled-verified-20261116/README.md)
then confirmed that the x86 ROM consumed both replies and advanced.

The flash mapping, DMA engine, reset selector, and host memory backing are
exploratory emulator assumptions. The stock fixture used synthetic ISP
absent-device statuses and forced vectors. The first spare's physical
pre-beep POST failure remains unexplained. This image is **not ready to
flash**.
