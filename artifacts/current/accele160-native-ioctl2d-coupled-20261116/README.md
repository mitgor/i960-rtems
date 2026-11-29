# Fifth native ROM reply consumed by QEMU, 2026-11-16

The [coupled gate](../../../rtems/accele160/emulator/qemu/test_native_rom_coupled.py) ran the saved x86 option ROM in modified QEMU 6.2.0 while the native RTEMS image executed in the exploratory i960 interpreter. The opt-in PCI model passed through only five bounded request shapes. The [gate receipt](native-coupled-gate.json) passed: all five native mailbox requests (`0x01`, `0x11`, `0x15`, `0xd0`, `0x2d`) completed with stock-captured payload bytes and status. The [ROM record](native-coupled-rom.json) shows no sixth mailbox within the 15-second replay window.

The fifth `0x2d` reply is the image's own 512-byte flash descriptor at `0xe0000..0xe01ff`, SHA-256 `8978657e4604967cabee7fdc7e9a7aba918201648ba541a93726e18330f78803`. The gate checks the exact saved request, the exact stock emulator reply, and that the candidate image contains those same descriptor bytes. The [QEMU trace](native-coupled-qemu.log) records the native DMA output and completion. The tested image SHA-256 is `6432d1ff7647d74ff2e4b12fb8d3d40c7323bd5eff618c80be290206338a8f4e`.

This is an offline model handoff. Stock captures used synthetic absent-device ISP statuses and forced vectors; no physical card response or cold boot has been measured. The first spare's pre-beep hang remains unexplained. The image is **not ready to flash**.
