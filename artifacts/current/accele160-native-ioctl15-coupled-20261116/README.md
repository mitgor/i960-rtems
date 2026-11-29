# Three native ROM replies consumed by QEMU, 2026-11-16

The [repeatable coupled gate](../../../rtems/accele160/emulator/qemu/test_native_rom_coupled.py)
ran the actual saved x86 option ROM in modified QEMU 6.2.0 while native
RTEMS executed in the exploratory i960 interpreter. QEMU's opt-in native
polling mode accepted only the first three exact ROM request shapes.

The [gate receipt](native-coupled-gate.json) passed: IOCTLs `0x01`, `0x11`,
and `0x15` completed with command ID `0x7f` and zero status. QEMU's
[byte trace](native-coupled-qemu.log) for `0x15` matched the stock 64-byte
fixture exactly, SHA-256
`e689c461818280041fc66e1a6c232210e9a708652df996b6d04692036717825a`.
The [ROM record](native-coupled-rom.json) then shows a fourth request,
`IOCTL 0xd0`. The native image does not answer that request.

This is an offline model handoff. The stock reply fixture came from
synthetic absent-device ISP statuses and forced vectors; no physical card
response or cold boot has been measured. The image is **not ready to flash**.
