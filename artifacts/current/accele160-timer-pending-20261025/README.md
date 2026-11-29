# Timer-0 pending-interrupt gate, 2026-10-25

Offline emulator work using saved images. The physical cards, remote PCI
configuration, and flash were not accessed.

An opt-in `--explore-timer-clock` mode advances one modeled 80303 bus clock
after each interpreted instruction. This ratio is an approximation; the
emulator does not have instruction-accurate cycle timing. Timer 0 now handles
its reload (`TRR0`), current count (`TCR0`), enable, auto-reload, and input
clock divisor in `TMR0`. A terminal count latches TINT0 in IPND bit 12.
The mode does not deliver an interrupt to the i960 core.

A synthetic ROM test set `TRR0=TCR0=3` and `TMR0=0x36` (divide-by-eight,
enabled, auto-reload). After 23 simulated bus clocks, TCR0 was 1 and IPND
was clear. The next clock reloaded TCR0 to 3 and set IPND bit 12. Clearing
IPND and advancing another 24 clocks repeated the event:

```
timer0=PASS prescale_8=PASS reload=PASS tint0_ipnd=PASS cpu_delivery=UNMODELED
```

The coupled QEMU/stock replay received Linux `myrs`'s first 64-byte
`SET_MEM_MBOX` request, then advanced 450 million instructions with this
clock mode. Timer 0 expired 179 times during the post-submission period.
At the end, `TRR0=0x0004c4b4`, `TCR0=0x00000fb6`, `TMR0=0x36`,
`IPND=0x00001000`, `IMSK=0x000010c7`, and CPU priority was 12 with global
interrupts enabled. The saved ROM's IMAP2=`0x00080000` maps TINT0 to vector
`0x82`, priority 16; the ROM interrupt table's vector entry points to
`0xc0000418`. These values show a timer request that should be eligible for
CPU delivery under the modeled state. The interpreter still has an empty
`Core::serviceInterrupt`, so it cannot run that handler. The software event
queues stayed empty; MU setup, unmask and receive each had zero visits, and
the mailbox did not complete.

The stock loader, candidate RTEMS scheduler, synthetic ISA, MU latch, and
coupled mailbox tests pass. The native-ROM flash gate remains inconclusive.

Register and timer semantics are from Intel's [i960 Jx User's Manual](https://bitsavers.trailing-edge.com/components/intel/i960/272483-001_Intel_i960_Jx_Microprocessor_Users_Manual_Sep94.pdf)
(chapters 13 and 14), with 80303 addresses from the [initialization guide](https://bitsavers.trailing-edge.com/components/intel/i960/80303/273395-005_80303_IO_Processor_Prog_Guide_and_Initialization_200104.pdf).
