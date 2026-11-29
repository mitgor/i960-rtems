# Stock ROM IOCTL 0x11 fixture, offline, 2026-11-16

The saved second-spare stock image was replayed in the exploratory i960
interpreter while the actual x86 option ROM ran in modified QEMU. The run
used synthetic absent-device ISP responses and forced interrupt sources;
no physical card was accessed. An opt-in QEMU trace saved each stock DMA
reply before the bytes were copied to guest RAM. The first `0x01` reply's
SHA-256 matched the previously saved 512-byte fixture exactly, checking
the trace path against independent earlier evidence.

The next [64-byte request](stock-ioctl-11-request.bin) has command ID `0x7f`,
opcode `0x20`, IOCTL `0x11`, a 128-byte transfer, and output address
`0x9f3e0`. Its [128-byte reply](stock-ioctl-11.bin) has only two nonzero
bytes: `0x10=1` and `0x28=1`. Request SHA-256 is
`c4b1250ea81160e80bf62221316291d20c580163c0a5eaee8821e14660d205b1`;
reply SHA-256 is
`67dc9bba5de17ef407a77f5e3382a7d89fcc4e7f7b4f287d7e682baece59ff32`.
The [fixture receipt](ioctl11-fixture.json), [ROM record](stock-rom.json),
[QEMU byte trace](stock-qemu.log), and [run summary](run.txt) preserve the
capture. The same run also saved later `0x15` and `0xd0` reply bytes for
future staged work.

These are stock **emulator** responses under an absent-device scan model.
The meaning and physical-card stability of the two set bytes have not been
verified. They must not be treated as measured live-card data or flash
clearance.
