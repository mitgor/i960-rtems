# Native i960 DMA1 controller-info reply, offline, 2026-11-16

The opt-in **emulator-only** image enables the host monitor, bounded first
mailbox ingestion, controller-info composition, and
`ACCELE160_EMULATOR_DMA1_REPLY=1`. The final
[packed image](native-dma1-v2-second-spare.bin) has SHA-256
`c93b8389f11e32c95456540141f1b79a2e076a588afc4d3ab90b5631703cc668`.
It was **not flashed** or sent to the remote PC. Its stock x86 option ROM,
descriptor, reset block, and other bytes outside `0x40000..0xbffff` are
unchanged from the second spare's two matching stock reads.

For the exact captured `GET_CTLR_INFO` request, the firmware builds one
32-byte-aligned six-word DMA1 descriptor. It accepts only output address
`0x9f3e0`, length 512, and command ID `0x7f`. It programs `NDAR1=0x1450`,
starts `CCR1=0x1440`, waits with a bound for CSR1 end-of-chain bit 8, then
publishes outbound MU message 0 `0x7f`, message 1 `0xfffffe00`, and doorbell
bit 0. The 32-byte alignment is calculated within a larger buffer because
the legacy GCC 3.3 COFF compiler capped declared object alignment at 16.

The [valid gate](dma1-v2-valid.json) read the local 512-byte buffer and all
512 bytes from the emulator's host DMA output. Both SHA-256 hashes equal the
saved exploratory stock reply,
`f6c00df3cd9e814b19876281d2f01623c9d4d6237325b9be502ace2258bda822`.
The emulator logged descriptor `c001cc00`, local buffer `c001c9e0`, host
address `0009f3e0`, and 512 copied bytes. The gate verified outbound MU
message 0, message 1, and doorbell; its `DMA1` report recorded state 2.

Four [rejection gates](dma1-v2-bad-opcode.json) passed: malformed opcode,
[unaligned output address](dma1-v2-bad-address.json),
[out-of-scope mailbox pointer](dma1-v2-bad-pointer.json), and a
[well-formed but different output address](dma1-v2-wrong-output.json). Each
left the outbound doorbell zero and made the DMA output unavailable. The
last case reached composition but was refused by the exact-destination
transfer guard (`DMA1` state `0x101`). The 17 native Python tests pass. The
cross-build and final packer receipts are [recorded](build-v2.log)
[here](pack-v2-receipt.json).

The DMA engine, host mailbox backing, and reset selector in this interpreter
are exploratory models. The static reply fields came from a stock replay
that used synthetic absent-device QLogic statuses and forced vectors. The
separate [simultaneous QEMU gate](../accele160-native-qemu-handoff-20261116/README.md)
has now consumed the first native reply and advanced the x86 ROM to its next
IOCTL. The previous HP Z400 pre-beep failure
is still unexplained. This image is **not flash-qualified**.
