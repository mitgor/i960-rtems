# Two native ROM replies consumed by QEMU, 2026-11-16

The [repeatable coupled gate](../../../rtems/accele160/emulator/qemu/test_native_rom_coupled.py)
ran the saved x86 option ROM in modified QEMU 6.2.0 while the native RTEMS
image executed in the exploratory i960 interpreter. QEMU accepted only the
first two captured mailboxes in its opt-in `explore-native-poll` mode. The
[gate receipt](native-coupled-gate.json) passed for image SHA-256
`135334f386c78dd7690324d669b3177d3dc8f207bae99e3c129bf2ef9b98a3c1`.

The [ROM record](native-coupled-rom.json) shows first IOCTL `0x01`, then
`0x11`, then a third submission, `0x15`. Both native completions had command
ID `0x7f` and status zero. The `0x11` residual was zero. QEMU's
[byte trace](native-coupled-qemu.log) for the second output matched the
[stock 128-byte fixture](../accele160-stock-ioctl11-20261116/stock-ioctl-11.bin)
byte for byte, SHA-256
`67dc9bba5de17ef407a77f5e3382a7d89fcc4e7f7b4f287d7e682baece59ff32`.
The third request is not answered by this native image.

This is an offline two-request handoff under exploratory emulator models,
not evidence of physical boot or flash readiness. The next staged task is
to interpret and implement the captured `0x15` response, then `0xd0` and
`0x2d`, with explicit request validation and rejection gates.
