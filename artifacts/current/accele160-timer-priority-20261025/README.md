# Stock interrupt-priority diagnosis, 2026-10-25

Offline work using the saved spare stock image and QEMU/interpreter on the
remote Linux host. No physical PCI register or flash access was performed.

The stock runtime at `c004cf70` loads `g0=6` and calls its priority-setting
helper at `c00503a0`. That helper passes a mask in `r4` and the new priority
bits in `g0` to `modpc r4,r4,g0`. The Jx manual specifies that `modpc`'s first
operand is a dummy, its second is the mask, and its src/dst operand supplies
the replacement PC bits and receives the old PC. The vendored interpreter
instead used the first operand as the mask and the second as replacement
bits. The focused synthetic ISA probe now verifies the old PC readback and a
priority change from 0 to 6. It passes after the fix.

The Jx reset sequence also loads ICON and IMAP0-2 from the control table
pointed to by PRCB+4. The saved ROM's control table at `0xfeffd8a0` contains
IMAP0=`0x4444`, IMAP1=`0x6754`, IMAP2=`0x00080000`, and ICON=`0x6000`.
The emulator now exposes these values after reset; the MU latch test asserts
them. Reset-time prefetch is excluded from the firmware MMIO audit.

The 450-million-instruction coupled stock replay still receives the exact
first 64-byte Linux `myrs` mailbox but leaves it pending. The new checkpoints
show:

```
stock_cpu_interrupt_state=0000010c
stock_interrupt_state=ff008500:00000000 ff008504:000010c7 ff008510:00006000 ff008528:00080000 ff000300:0004c4b4 ff000304:0004c4b4 ff000308:00000036
stock_scheduler_state=c00c3690:00000000 c00c3700:00000000 c04016a0:00000000 c00c0274:00000000 c03e2740:00000000 c00c0270:00000000 c00c0278:00000000 c0400e70:00000005
```

The low byte of CPU state is priority 12; bit 8 reports enabled interrupts.
Timer 0 has a programmed reload and count of `0x4c4b4`, and mode `0x36`
enables it with auto-reload and a bus-clock divide-by-eight setting. The
mapped timer-0 vector from IMAP2 is `0x82`, priority 16, above the observed
CPU priority 12. The model stores these timer registers but does not decrement
the count or deliver an interrupt. The software queues stay empty, and the
startup command dispatcher, MU setup, unmask, MU polling, dispatcher, and
receive routine each recorded zero visits in the replay.

The focused ISA test, stock loader gate, candidate RTEMS scheduler gate,
MU latch test, and coupled stock replay passed. These are emulator checks,
not proof of hardware boot. A timer clock model and architected i960
interrupt entry are the next missing capabilities; the mailbox is still
uncompleted and the native-ROM flash gate remains inconclusive.

Primary references: Intel's [i960 Jx User's Manual](https://bitsavers.trailing-edge.com/components/intel/i960/272483-001_Intel_i960_Jx_Microprocessor_Users_Manual_Sep94.pdf)
(sections 6.2.43, 8, 13, and 14), and the [80303 initialization guide](https://bitsavers.trailing-edge.com/components/intel/i960/80303/273395-005_80303_IO_Processor_Prog_Guide_and_Initialization_200104.pdf)
(PRCB and control-table initialization).

## Later correction, 2026-11-15

The priority-12 observation above was an interpreter layout error. The
[Intel 80303 Developer's Manual](https://archive.decromancer.ca/bitsavers.org/components/intel/i960/273353-001_Intel_80303_IO_Processor_Developers_Manual_May2000.pdf),
section 3.6.3, places PC priority at bits 16–20 and the state flag at bit 13.
The vendored `ProcessControls` bitfield placed priority at bit 15. A traced
stock `modpc` at `c00503ac` changes priority 0 to **6**, matching the
firmware's operand; the old layout reported 12. In the corrected replay,
ISP vector `0x42` and MU vector `0x62` pass the CPU priority gate without
forced entry. Interrupt source routing is still an emulator diagnostic.
