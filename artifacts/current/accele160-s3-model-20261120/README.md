# Intel 28F008S3 offline command model

The [standalone model](../../../rtems/accele160/native_rom/s3_model.py) follows
Intel's [3 Volt FlashFile 28F008S3 datasheet, order 290598-005](https://netwinder.osuosl.org/pub/netwinder/docs/nw/flash/29059805.pdf),
especially its memory map, Tables 3, 4 and 6, and Sections 3.4, 4.5–4.10.
It represents a 1 MiB x8 array with sixteen 64 KiB blocks, read-array,
identifier and status modes, two-cycle erase/program/lock commands, block and
master lock-bits, sticky status errors, and a logical RP# override and VPP
permission flag. Each `tick()` completes one pending write-state-machine
operation; it is an abstract scheduler step, **not** a device timing claim.

The [seven model tests](../../../rtems/accele160/native_rom/test_s3_model.py)
pass. They cover identifiers, erase/program sequencing, invalid confirmation,
low VPP permission, block/master lock behavior, interrupted erase, and
interrupted lock configuration.
When an operation is interrupted by RP# reset or power cycle, the model marks
the affected block unknown and refuses to assert its contents until a full
modeled erase resolves it. An interrupted lock change similarly leaves the
lock state unknown and blocks further modeled writes. Intel says the contents
may be partially altered;
the model deliberately does not invent a deterministic partial bit pattern.

The [current candidate replay](replay-receipt.json) starts with the installed
passive image SHA-256 `4cdfbf29ea7fddb8b667bc3eddd7efa43e95d160df4fcbd51070a974c00edc5b`
and reaches the reviewed updater candidate SHA-256
`2aa1d5a8dfbfc99be8d9b1c302a6adaf30ad9f569a6b3ff2a620289a3dab9fe2`.
Only block `0x40000` changed. The replay issued one modeled erase and 27,042
modeled byte-program commands, then checked the full 64 KiB block and 1 MiB
array byte for byte.

One test deliberately requests a 0→1 change without erase. The model leaves
the cell at 0 while status shows ready, so independent array readback catches
the mismatch. This status behavior is an **inference** from Intel's statement
that the internal program verify detects only failures to program 1→0; it is
not a physical measurement of this card.

This model omits electrical voltage thresholds, board VPP routing, bus cycle
timing, command suspend/resume, actual WSM latency, analog partial-write
outcomes and chip errata. It is **not** connected to `updater_service.c` or a
flash writer. The replay is offline only and does not qualify an in-system
flash operation.
