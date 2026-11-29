# Two-function QEMU bridge and stock PCI readiness, 2026-10-25

Read-only `lspci` inspection of the working original card at `192.168.2.80`
confirmed PCI `37:09.0` is Intel bridge `8086:2962` (revision 02), while
`37:09.1` is Mylex RAID `1069:0050` (revision 02). The captured
[PCI identities and bridge configuration](live-pci-identities.txt) are the
basis for the offline QEMU model. No register or flash writes were made to
the live card.

The QEMU 6.2 probe now uses a conventional PCI bridge at slot 5 function 0
and the existing RAID BAR/mailbox device at function 1. Each function's PCI
command write is mirrored through the emulator socket into the i960's local
`0x1004` or `0x1204` word. This is a command-word model; other ATU and bridge
configuration side effects are still incomplete. The interpreter socket can
accept a second test connection after QEMU closes so the test can inspect
the local state and advance stock firmware.

`test_pci_commands.py` passed against the saved stock flash:

```text
pci_functions=PASS bridge=8086:2962 raid=1069:0050 command_mirror=PASS
stock_pci_readiness=PASS gate_exits=1 doorbell_bit1=PENDING
```

The gate exit follows *QEMU PCI configuration writes*, with no direct `H`
injection. Stock then waits for inbound doorbell bit 1, which the current
model does not generate from host startup. No firmware mailbox completion was
observed. The two-function `test_pci_bar.py`, `test_live_bridge.py`, and
`test_mailbox_submit.py` all passed, with LP completion explicitly pending.
The live-bridge and LP mailbox tests also passed against the saved native
RTEMS candidate; its report word was `0x32544753`.
The two-function [QEMU option-ROM run](option-rom-two-function.json) executed
the saved stock ROM entry, logged 60 RAID configuration accesses and zero
BAR accesses in the bounded 2-second TCG run. This does not reproduce the
physical pre-beep failure; the whole-card flash gate remains inconclusive.

A coupled 2-second SeaBIOS/option-ROM run recorded both local command words
as `0x00000103`, inbound doorbell `0`, and zero BAR accesses. A subsequent
one-million-instruction stock step remained in the first readiness gate
(`gate-loops=19608`, `gate-exits=0`, no CPU fault). The PCI-command bit 2
required by stock is absent in this bounded BIOS phase. The qtest gate above
proves the linkage when a host explicitly enables bus mastering; it does
not imply SeaBIOS did so. Linux guest initialization and a real host source
for doorbell bit 1 remain open.
The later [legacy Mylex callback gate](../accele160-bcv-gate-20261025/README.md)
found that standard SeaBIOS supplies BDF zero to this ROM's boot callback,
causing an early return. An isolated BIOS variant passes the device BDF and
reaches five ROM BAR writes, including ACK-status.

The subsequent [LP initialization replay](../accele160-lp-init-20261025/README.md)
identified the `myrs` ACK-status host write and tested a provisional
BAR0-to-i960 bit-1 mapping. It advances stock past this second wait; the
mailbox command still does not complete.

Implementation: [QEMU device](../../../rtems/accele160/emulator/qemu/accele160.c),
[coupled test](../../../rtems/accele160/emulator/qemu/test_pci_commands.py),
[emulator bridge](../../../rtems/accele160/emulator/runner.cc).
