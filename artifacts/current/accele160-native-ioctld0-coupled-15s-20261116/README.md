# Four native ROM replies consumed by QEMU, 2026-11-16

The [coupled gate](../../../rtems/accele160/emulator/qemu/test_native_rom_coupled.py) ran the saved x86 option ROM in modified QEMU 6.2.0 while the native RTEMS image executed in the exploratory i960 interpreter. Its opt-in PCI model accepted only the first four exact request shapes. A 15-second replay produced the [passing gate receipt](native-coupled-gate.json): `0x01`, `0x11`, `0x15`, and `0xd0` completed with the stock-captured payload bytes and status. The [ROM record](native-coupled-rom.json) then shows the next request, `0x2d`, which is not yet implemented.

The fourth 128-byte reply SHA-256 is `1d95c27f723ca58bd833bf6224c4eb5f23bb2a56113865febb0dc9c625fca276`. The [QEMU trace](native-coupled-qemu.log) records the mailbox, DMA payload and completion. The first 8-second attempt in [the earlier run](../accele160-native-ioctld0-coupled-20261116/) completed `0xd0` but expired before the ROM submitted `0x2d`; the longer run resolved that timing ambiguity.

[Direct emulator gates](../accele160-native-ioctld0-20261116/) separately checked a valid fourth request and a malformed 127-byte request. The latter was rejected without a DMA reply or completion doorbell. The [image](../accele160-native-ioctld0-20261116/native-four-replies-second-spare.bin) has SHA-256 `7edd77dd64ae1188128586a34a3d1dcb5b5d139bf1a339f1b45008770eb6f1a0`.

This is an offline model handoff. The stock replies came from synthetic absent-device ISP statuses and forced vectors; no physical card response or cold boot has been measured. The image is **not ready to flash**.
