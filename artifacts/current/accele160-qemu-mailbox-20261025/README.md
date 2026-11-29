# LP hardware-mailbox submission gate, 2026-10-25

This offline test replays the first Linux `myrs` initialization request's
host-side sequence for the AcceleRAID 160 PCI ID `1069:0050`. The pinned
Linux v6.8 `myrs.c`/`myrs.h` select the DAC960 LP path for device `0x0050`.
That path writes the guest physical address of a 64-byte `SET_MEM_MBOX`
request at BAR0 `0x10..0x17`, then writes `0x01` to IDB at `0x20`. QEMU now
uses PCI DMA to fetch those 64 bytes and forwards the exact request to the
i960 interpreter's local socket trace. The qtest supplies the request and
register writes; this is not a booted Linux `myrs` driver run.

The [test program](../../../rtems/accele160/emulator/qemu/test_mailbox_submit.py)
uses guest RAM address `0x00100000`, tag 1, opcode `0x20`, control `0x40`,
mailbox-ring sizes 32/4 KiB, subcommand `0x8e`, and distinct guest addresses
for firmware status, command ring and status ring. It first tries the IDB
write with PCI bus mastering disabled: the request is rejected and IDB stays
clear. After enabling bus mastering, QEMU fetches exactly 64 bytes. The i960
side logs tag 1, opcode `0x20` and subcommand `0x8e`. IDB then reports busy
and four bounded ODB polls report no status. No completion is fabricated.
The guest RAM addresses are test fixtures, not DMA addresses captured from
the physical card.

| Image | SHA-256 | DMA submission | Controller trace | Completion |
| --- | --- | --- | --- | --- |
| Spare stock | `fadd2b0f6ed9bb88d7c846edd235e5e222cbe3a990b694115c5fa66170e7a816` | PASS | PASS | pending |
| Exact failed-spare candidate | `6f16d71310d75937b5f3961b1faae81eab3258a29371c8505d788c50c545e3bd` | PASS | PASS | pending |

The [gate output](gate.txt) records both runs. Static BAR, live PIATVR/RAM,
standalone i960 ISA, pinned stock loader and pinned candidate scheduler
regressions passed after the change. The tested QEMU binary SHA-256 was
`54f5aec106ab461471ad80cd8b342b5982222ac96005f5715ab27bcf37ca7d00`;
the interpreter SHA-256 was
`97c383626395922925143a876b08a845609bee6a7041c7549838d4cefeffcc12`.

Only saved images and QEMU guest RAM were accessed. The live working card and
remaining spare were untouched. The interpreter accepts the request as a
trace event after its bounded boot run; it does not yet make stock firmware
consume the mailbox, write an 8-byte status entry back to guest RAM, or raise
an interrupt. Consequently there is no stock completion baseline in this
emulator and no new evidence about the physical pre-beep failure. The next
gate is controller-side command execution and status DMA for stock firmware,
then a differential run against the exact failed-spare image. No flash test
is justified by this transport gate.
