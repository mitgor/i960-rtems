# Stock LP mailbox path, 2026-10-25

This is an offline analysis of the saved AcceleRAID 160 stock ROM. The
interpreter was run with the exploratory `--board-id=11` override, based on a
post-boot observation on the original card rather than a reset-time
measurement. No card or flash was accessed.

The [100-million-instruction stock trace](stock-watch.txt) reaches runtime at
cycle 48,565,709. At the budget stop, `c03e5bd0` points to the queue object
at `c048e700`, but its ring pointer at offset `+0xc` is zero. Counters for
the hardware dispatcher `c004e870`, hardware receiver `c004e660`, ring
consumer `c004fa50`, ring copy `c004fa7c`, and completion `c004e7dc` are all
zero. The frequently sampled `c00103f0` path calls callbacks at `c000a210`
and `c000a230`, in the loader page. This run therefore gives no stock
controller-side completion baseline; the ring consumer cannot service the
first `SET_MEM_MBOX` while the ring is unconfigured.

Static disassembly of the decompressed stock runtime (base `c0010000`) shows
the earlier hardware path:

| Address | Observed instruction/path | Meaning for the model |
| --- | --- | --- |
| `c004e494` | `st -1,0x1324` | The firmware clears local inbound-interrupt status during MU initialization. Plain RAM storage is wrong for this register. |
| `c004e49c` | `st -1,0x1328` | It masks local inbound interrupts during setup. |
| `c004e528`, `c004e5a8` | loads `c004e660`, then stores it at queue-object `+0x4c` | Registers the hardware receive callback. |
| `c004e870` | reads `0x1320`, checks bit 0, calls `c004e660` | Dispatches a hardware doorbell. |
| `c004e6b8` | loads words at `0x1310` and `0x1314` | Receives host mailbox/address words. |
| `c00535a4` | reads `0x1324`, checks bit 2, calls `c004e870` | Interrupt-side polling path. |
| `c004fa50` | reads ring pointer from queue-object `+0xc` | Later memory-mailbox path; pointer is zero in the stock trace. |

Register names and offsets are from the [Intel 80303 initialization
guide](https://www.bitsavers.org/components/intel/i960/80303/273395-005_80303_IO_Processor_Prog_Guide_and_Initialization_200104.pdf):
IMR0/IMR1 at `0x1310/0x1314`, inbound doorbell at `0x1320`, inbound interrupt
status/mask at `0x1324/0x1328`. The control flow above is from our stock-ROM
disassembly and remains a static inference until exercised dynamically.

Two independent gaps prevent that exercise today. QEMU fetches and traces the
64-byte request but its `M` bridge message does not latch the address into
the i960 MU registers or raise the inbound doorbell. In the vendored sim5
core, `Core::serviceInterrupt` is still a TODO, so even a correct MU event
would not enter the firmware ISR. The MU registers in `NativeCore.cc` are
presently plain storage, including status registers with write-to-clear
behavior. Finally, the bridge server starts only after the fixed CPU budget;
it cannot interleave a host command with firmware execution.

The next useful offline gate is: implement local MU status/doorbell semantics
and a synchronized bridge event; implement 80303 interrupt entry in sim5;
deliver the host address and doorbell; observe stock entering `c004e870`
and `c004e660`; only then model the firmware's DMA read/status write and
compare the exact failed-spare candidate. The physical pre-beep failure is
still unexplained, and this evidence does not justify another flash.
