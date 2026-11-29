# Native i960 first-ROM handoff in simultaneous QEMU, 2026-11-16

The [repeatable gate](../../../rtems/accele160/emulator/qemu/test_native_rom_coupled.py)
started the native RTEMS [DMA1 prototype](../accele160-offline-dma1-20261116/README.md)
in the exploratory i960 interpreter and ran the actual saved x86 option ROM
in modified QEMU 6.2.0 with the experimental SeaBIOS. QEMU's new opt-in
`explore-native-poll` mode accepts only the captured `GET_CTLR_INFO` request
(`0x20`/`0x01`, ID `0x7f`, DMA `0x9f3e0`, 512 bytes) and one completion. It
enables the interpreter's bounded DMA1 model, steps the native firmware,
copies its verified DMA output into guest RAM, and exposes the MU status and
doorbell. This mode is separate from the existing stock interrupt-driven
exploration path.

The [gate result](native-coupled-gate.json) passed with image SHA-256
`c93b8389f11e32c95456540141f1b79a2e076a588afc4d3ab90b5631703cc668`.
QEMU's [ROM trace](native-coupled-rom.json) shows the exact captured first
mailbox, native completion with status zero and residual `0xfffffe00`, and
then a second mailbox with IOCTL `0x11`. That second submission shows the
x86 ROM advanced after the first native reply. The [QEMU log](native-coupled-qemu.log)
and [i960 log](native-coupled-emu.log) preserve the run. The second request
is not answered by this native image, so the ROM remains in its poll loop.

This verifies a first end-to-end **offline model** handoff, not a physical
boot. The interpreter's reset selector, host mailbox backing, DMA engine,
and interrupt routing are exploratory; stock-replay reply fields may depend
on real hardware state. The HP Z400 pre-beep failure of the first spare is
still unexplained. The image is **not flash-qualified**. The next offline
step is to capture and implement the ROM's `0x11` response, then the later
observed IOCTLs, while keeping each request and output bounded.
