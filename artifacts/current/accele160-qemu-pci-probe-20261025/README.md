# AcceleRAID PCI option-ROM probe, 2026-10-25

The working original card at `0000:37:09.1` was inspected through read-only
PCI configuration access on the Linux host at `192.168.2.80`. The
[capture](live-pci.txt) records `1069:0050`, subsystem `1069:0054`, revision
`02`, class `0104`, and an 8 KiB prefetchable BAR0. No card register or flash
write was issued. The remaining spare was not installed or programmed.

The custom [QEMU 6.2 PCI probe](../../../rtems/accele160/emulator/qemu/README.md)
was built as `qemu-system-x86_64`, SHA-256
`766a246161d47444d22775a8fad0e6a57c3622dea5a0a53160bcf16f3cbdfef7`.
Its [qtest gate](pci-bar-gate.txt) verified device identity, the 8 KiB BAR0
size mask, readback, and loading of two distinct controller RAM snapshots.
The probe exposes the real saved x86 option ROM on the PCI
device, rather than through QEMU's generic `-option-rom` option.

The [stock](stock-aperture.bin) and [candidate](candidate-aperture.bin) 8 KiB
BAR seeds were exported from the i960 emulator's `0xc0000000..0xc0001fff`
RAM after the stock 60-million-instruction budget and candidate zero-code
park, respectively. Their SHA-256 values are
`d3bae6cdebd084fa302349b8f958d7d1ab29b8db02adb99f46c6c833ed94bec9`
and `713bb0dfb773530262a11eaff925824f53eb88aaf3933a8a866fb7c08f55a5fe`.
The candidate seed contains the `SGT2` and `PASS` report words, and qtest
read the report through QEMU BAR0. Mapping this RAM range into BAR0 is an
exploratory hypothesis based on the earlier aperture work, not a measured
power-on state. These are static snapshots with no live mailbox coupling.
The snapshot-capable i960 emulator SHA-256 was
`b75b1463e8410cd87f7b1cc6200cf75d5b3b0b2251c34c6a3ee6b4f657c41d73`;
its [ISA, stock and candidate regression gates](controller-regression.txt)
passed for both cards after the snapshot option was added.

The [spare stock](stock.json) and [exact failed-spare candidate](candidate.json)
both recorded execution at `0xc0003` under SeaBIOS. This was later identified
as the **VGA ROM**, not the Mylex ROM; the 331 translated blocks below are
VGA blocks. They produced the same trace SHA-256
`3b4678844060c5a6cc184d97b4d888f8bbaebb752f54881f71f0a787399f3a93`.
The full [stock](stock-rom-trace.txt) and [candidate](candidate-rom-trace.txt)
ROM traces are byte-identical. Each run logged 70 standard PCI configuration
accesses, **zero extended-configuration accesses, and zero BAR0 accesses**.
The [corrected Mylex trace](../accele160-bcv-gate-20261025/README.md)
locates its entry at `0xcb003` and explains the early return under standard
SeaBIOS.

This is a host-side entry and PCI identity gate only. The QEMU device has no
live i960 link, mailbox completion, DMA, or interrupt behavior. The stock and
candidate ROM bytes are identical, and SeaBIOS never reads the seeded BAR0,
so this run has no firmware-dependent host interaction to distinguish. It does not reproduce
the HP Z400 BIOS or explain the physical card's pre-beep failure. The next
modeling step is to couple BAR0 and controller state to the i960 interpreter
and obtain a host workload that actually accesses that state, while keeping
the stock image as the reference. No further flash is justified by this gate.
