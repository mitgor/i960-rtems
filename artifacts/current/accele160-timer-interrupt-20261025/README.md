# Timer interrupt entry gate, 2026-10-25

Offline work using saved card ROM images on the remote test host. No physical
card configuration or flash was changed.

The opt-in `--explore-timer-interrupt` mode advances the approximate timer
clock, checks IPND/IMSK/ICON and CPU priority, then delivers TINT0 using the
IMAP2 vector. The i960 model creates an interrupt frame, records PC/AC, and
sets interrupt return type. An empty software pending-vector bitmap no longer
becomes a spurious vector `0xff`. The clock assumption remains one simulated
bus clock per interpreted instruction, not measured board timing.

The synthetic `test_interrupt.py` ROM maps TINT0 to vector `0x82`, installs
a handler at `0xfeff0100`, and checks that it makes a nested call, increments
one RAM word, and returns to `0xfeff0038`:

```
timer_interrupt=PASS vector=82 handler=feff0100 nested_call=PASS return_ip=feff0038 marker=1
```

The first stock replay reached the ROM handler at `0xc0000418` but faulted
after executing at `0xc001c5fc`. An initial analysis used the older updater
firmware disassembly, which labels that address `callx`; this was wrong for
the installed spare-card image. The [actual paused runtime page](stock-runtime-c001c000.bin)
(SHA-256 `d75c2a78918e5cb14b6584209c5800fa8d73a7ff697ad3997152aeeb8edd2756`)
has `ret` at `c001c5fc`. Nested calls in the ISR overwrite sim5's frame RIP
with `c001c5f0`. Interrupt return now reads the separately saved interrupted
IP from the emulator return stack, which survives those nested calls.

The corrected coupled QEMU/stock replay submits Linux `myrs`'s first
64-byte `SET_MEM_MBOX` request and advances 450 million i960 instructions.
Timer 0 expires 179 times; 55 interrupt entries run without a CPU fault.
The word at `c00c3690` advances to `0x23d`, while MU setup, unmask,
dispatch, and receive each have zero visits. The inbound mask is
`0xffffffff`; the mailbox remains pending:

```
timer_interrupt_gate=PASS vector=82 handler=c0000418 deliveries=55 fault=NONE completion=PENDING
```

The [exact installed runtime code at `c004d000`](stock-runtime-c004d000.dis)
was dumped after the stock loader; its 28 KiB [binary](stock-runtime-c004d000.bin)
has SHA-256 `9c6722ef6d77e69dfd28f88c29f8700b0ddc10c7a90111ab18946515287821be`.
At the observed loop IP `c004d438`, firmware ORs `c00c3700`, `c00c0300`,
`c04016a0`, and the word at `0x118` in the object pointed to by `c04ad650`.
All four are zero after 450 million instructions, so the branch at
`c004d458` skips dispatch. Its next queue count at `c03e1e20` is also zero.
Timer delivery has advanced counters, but has not supplied work to this loop.
The exact runtime page confirms the existing MU setup/unmask addresses near
`c004e450` and `c004d7fc` for this image.

An exploratory watch of `c011e22c` found it zero in the model, whereas a
saved live-card RAM capture contains `c0110780` with populated function
pointers. That discrepancy is real, but it did **not** cause this ISR fault.
The watchpoint was removed after the corrected runtime disassembly identified
the return bug. The updater disassembly and installed stock image must be
kept distinct in future static analysis.

The synthetic interrupt, timer, ISA, MU, stock loader, candidate scheduler,
and five-million-instruction countdown-only QEMU checks passed. The native-ROM
whole-card gate remains inconclusive. The next offline milestone is to trace
the startup path beyond the idle event loop, without assuming that a pending
mailbox means a completed command.

## Startup and scan trace

The next offline trace used the exact installed runtime, not the older updater
disassembly. The [board callback bytes](stock-runtime-c0054000.dis) show that
`c0054580` programs the 80303 timer registers and returns. The initializer
then passes `c004d710`, `c004d720`, `c004d728`, `c004d730`, `c004d740`,
`c004d778`, `c004d790`, and `c004d794`; it branches at `c004d798` to the
[board-status timer](stock-runtime-c0082d00.dis) at `c0082dd0`.

The [startup monitor](stock-runtime-c009f000.dis) is created at `c009fb60`.
Its first callback at `c009fcc0` enters state 1, allocates an 85 KiB workspace
successfully through `c00a0930`, and invokes the
[scan scheduler](stock-runtime-c002f000.dis) at `c002f680`. The scan callback
at `c002f840` also runs once, entering scan state 0. At the end of a
900-million-instruction coupled QEMU replay, the startup monitor is in state
14 at `c03e4710`, with its workspace pointer at `c03e4718`. Timer 0 has
expired 359 times and delivered 235 interrupts without a CPU fault. The
startup monitor and scan callback each ran once; MU unmask, dispatch, and
receive still have zero visits, the inbound mask remains `0xffffffff`, and
the Linux mailbox is pending. A longer runtime alone has not resolved the
scan-to-MU handoff. The scan object's final state and completion producer are
the next evidence to capture before modeling any device response.

The additional bounded installed-runtime dumps are
[`c0054000`](stock-runtime-c0054000.bin) (SHA-256
`cfcee9c711ef325b34da413d1b81b4c50fe4708cc4c250990ce2eb36eff542ce`),
[`c0082d00`](stock-runtime-c0082d00.bin) (SHA-256
`7d8f5eec39f97f25bd22543dfc9491cd345bfb970c0a6d0837e222ce1e7a833f`),
[`c009f000`](stock-runtime-c009f000.bin) (SHA-256
`974e6dd4f5659a3534f4183e40661907022371615aa3100d61f9e477137dd6d0`),
and [`c002f000`](stock-runtime-c002f000.bin) (SHA-256
`fa5209a8b375eb7ac34555368596dada48f99bbc33fef8ff3a509c799ebccb91`).

Interrupt frame behavior follows Intel's [i960 Jx User's Manual](https://bitsavers.trailing-edge.com/components/intel/i960/272483-001_Intel_i960_Jx_Microprocessor_Users_Manual_Sep94.pdf),
chapter 8. Timer and register context uses the [80303 initialization guide](https://bitsavers.trailing-edge.com/components/intel/i960/80303/273395-005_80303_IO_Processor_Prog_Guide_and_Initialization_200104.pdf).

## Secondary PCI and ISP mailbox gate

The zero-channel scan was due to the missing secondary PCI device model.
`--explore-qlogic-pci` returns the five configuration dwords captured from
the installed ISP10160 at slot 16; stock discovers one channel and enters
QLogic setup. The [exact installed runtime](stock-runtime-c006b000.dis)
([24 KiB binary](stock-runtime-c006b000.bin), SHA-256
`ca68a2c869935b04347b6f975662790da3006a17cc6cdf798a655f2a6f70ad85`)
shows the mailbox routine at `c006bc30`: command `0x5000` in HCCR `+0xc0`,
then ISR `+0x0a` bit 2 and semaphore `+0x0c` bit 0. Without an ISP response,
the emulator loops in its calibrated delay routine.

The separate `--explore-isp-mailbox` experiment models the register test
(`0x0006`), word access (`0x0004`/`0x0005`), DMA load/dump
(`0x0001`/`0x0003`, `0x0009`/`0x000a`), and checksum (`0x0007`) with a
64K-word RISC RAM backing store. The direct `test_isp_mailbox.py` check
passes handshake, RAM readback, a 32-word DMA round-trip, checksum rejection,
and invalid-bus hold. The first `0x0009` request has `MB1=0x1000`,
`MB2=0xfe60`, `MB3=0x0df0`, `MB4=0x0020`, `MB5=0x5555`.
The bus address `0xfe600df0` maps to controller RAM `0xc0600df0`, where
the stock runtime wrote words `0..31`; the following dump verifies them.

Stock then loads its ISP firmware and issues checksum verification. The sum
of the loaded words from ISP RAM `0x1000` to `0x4379` is zero. The
[captured ISP image](isp-risc-stock-1000-4379.bin) is 13,177 little-endian
words (26,354 bytes), SHA-256
`4470b91079573f60249998eb1b8f9e9fe33b5abac44938cb97eea85c56e90d13`.
Its first words `0804 1041 0000 3379` include the declared `0x3379`-word
length. The coupled replay completes 61,448 modeled ISP commands with no
i960 fault and stops at `0x0002` (execute firmware). ISP instruction
execution, its subsequent mailbox behavior, and the host `SET_MEM_MBOX`
completion remain unmodeled; this is not a whole-card boot result.

The offline [ISP image inspector](../../../rtems/accele160/emulator/qemu/inspect_isp_risc.py)
confirms the image ends at ISP word address `0x4379`, its 16-bit word sum is
zero, and its packed text reads `ISP1216 Firmware  Version 10.01`.
Its four regression checks reject truncation, checksum damage, and an
out-of-range second header word. QLogic's published
[ISP12160 firmware](https://kernel.googlesource.com/pub/scm/linux/kernel/git/jic23/iio/+/1da177e4c3f41524e886b7f1b8a0c1fc7321cac2/drivers/scsi/ql12160_fw.h)
also starts `0804 1041`; this is evidence of a shared header pattern, not an
instruction-set specification. The exact ISP reset/execute behavior and
instruction encoding remain unknown, so `0x0002` is intentionally incomplete.

## Protocol-only ISP host-flow probes

An explicit `--explore-isp-execute-ack` stub responds to `0x0002` only after
the captured ISP1216 image's address, length, opening words, 16-bit sum, and
FNV-1a byte-stream fingerprint match. The fingerprint is a replay guard, not
firmware authentication. The [execute-only replay](execute-ack-replay.log) acknowledges two
`0x0002` calls and next holds at `0x0008` (about firmware). A second explicit
`--explore-isp-about-ack` stub returns major/minor `10.01` from the captured
image text. The [combined replay](about-ack-replay-final.log) reaches
`0x0010` (initialize request queue) and holds. The installed i960 routine at
`c006d3b0` stores the about-firmware response words into its channel state.
QLogic's [host driver](https://kernel.googlesource.com/pub/scm/linux/kernel/git/ralf/linux/+/refs/tags/linux-2.6.7-bk9/drivers/scsi/qlogicisp.c)
identifies `0x0008` as ABOUT FIRMWARE, reads major/minor from MB1/MB2, and
identifies `0x0010` as INIT REQ QUEUE. These are forced protocol responses,
not ISP firmware execution. The Linux `SET_MEM_MBOX` completion is still
pending, and no physical card operation was performed.

The subsequent `--explore-isp-queue-ack` mode validates a nonzero ring count
up to 1024, a zero initial index, 16-byte alignment, and a complete 64-byte
entry range inside the observed `0xfe000000..0xff000000` DMA aperture. It
only stores ring base/count. The [queue replay](queue-ack-replay.log)
(SHA-256 `fe3863875cc565f21de369f82fe9603251ea2c4c9696adde10f4ae911f906760`)
registers request `0xfe600df0` × `0x100` entries and response
`0xfe604df0` × `0x80` entries, each twice, with no i960 fault. The next held
command is `0x0032`, SET RETRY COUNT (`MB1=0`, `MB2=2`). No IOCB was fetched
or executed, so the host Linux mailbox is still pending.

Register names and command numbers were checked against FreeBSD's
[ISP register definitions](https://raw.githubusercontent.com/freebsd/freebsd-src/releng/12.4/sys/dev/isp/ispreg.h)
and [mailbox opcodes](https://raw.githubusercontent.com/freebsd/freebsd-src/releng/12.4/sys/dev/isp/ispmbox.h).
