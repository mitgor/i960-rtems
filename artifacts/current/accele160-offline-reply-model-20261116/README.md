# Native i960 local controller-info reply, offline, 2026-11-16

This **unflashed, emulator-only** second-spare image enables
`ACCELE160_OBSERVE_HOST_EVENTS=1`, `ACCELE160_READ_ROM_MAILBOX=1`, and
`ACCELE160_COMPOSE_CTLR_INFO=1`. Its image SHA-256 is
`c8f41706d963659acb56776eece683766fb1a2d0b1c08d4d15d1008e23c1453e`.
The image preserves stock bytes at `0x00000..0x3ffff` and
`0xc0000..0xfffff`, including the x86 option ROM, card-specific descriptor,
and i960 reset block. Only the main firmware area changed.

After the previously bounded first ROM mailbox is accepted, the i960 reads
the descriptor from flash mapping `0xfefe0000` and the product string from
`0xfeff0040`. It composes the 512-byte controller-info reply in local RAM.
The `RPL0` report records state `2` and FNV-1a `0xcf28fbb5`. The
[bytewise gate](reply-valid-bytewise-2.json) read the 512-byte local buffer at
`0xc001c830` through the interpreter bridge and matched the saved exploratory
stock reply exactly. This checks more than the digest alone.

[Bad opcode](reply-bad-opcode.json), [bad output address](reply-bad-address.json),
and [out-of-scope mailbox pointer](reply-bad-pointer.json) gates all passed.
They left reply state and digest zero. The inbound MU mask stayed
`0xffffffff`; the firmware did not acknowledge the doorbell. The 17 native
Python tests and the host C sanitizer composer test passed. The legacy
i960 GCC 3.3.6 cross-build passed, with details in [build.log](build.log) and
[packer receipt](pack-receipt.json).

The stock reply was captured in an exploratory interpreter run with
synthetic absent-device QLogic statuses and forced vectors. Static fields
outside product and serial may change with real hardware state. The flash
mapping and timing have not been validated on a cold-booted physical card.
No output DMA, outbound MU message, interrupt, or command completion has
been implemented. The HP Z400 pre-beep failure of the first spare remains
unexplained. This image is **not flash-qualified**.
