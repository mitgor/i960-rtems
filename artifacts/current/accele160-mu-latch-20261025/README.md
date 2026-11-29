# Inbound MU latch gate, 2026-10-25

This offline step couples QEMU's first LP mailbox submission to a minimal
80303 inbound message-unit model in the i960 interpreter. No physical card,
flash, or PCI device was accessed. Both saved spare images were used.

The QEMU device still fetches exactly 64 request bytes from guest RAM. Its
bridge `M` event now latches the guest DMA pointer into local IMR0/IMR1,
asserts inbound-doorbell bit 0, and records message and doorbell status.
CPU-side writes to the message-unit status and doorbell registers clear
the latched bits. The bridge has bounded test-only CPU stepping (`S`) and
local MU inspection (`I`/`C`) so a host event can be observed without
pretending that a command completed.

The [MU test](../../../rtems/accele160/emulator/test_inbound_mu.py) passed on
both saved spare images: address `0x00100000` appears in IMR0, the inbound
doorbell and status assert, clearing message status preserves the pending
doorbell, clearing the doorbell removes its status, and 4096 post-submission
CPU steps execute. The [existing QEMU submission
test](../../../rtems/accele160/emulator/qemu/test_mailbox_submit.py) still
passes with the rebuilt emulator; the stock loader and exact failed-spare
RTEMS scheduler gates also pass. The results were:

```
inbound_mu=PASS message_words=PASS doorbell=PASS status_clear=PASS cpu_step=PASS completion=PENDING
inbound_mu_mask=ffffffff
checkpoint cpu-interrupt-state prcb=feffdd20 table=feffd910 priority=30 enabled=1
inbound_mu=PASS message_words=PASS doorbell=PASS status_clear=PASS cpu_step=PASS completion=PENDING
inbound_mu_mask=ffffffff
checkpoint cpu-interrupt-state prcb=feffdd20 table=feffd910 priority=0 enabled=0
candidate_rtems=PASS image=spare worker_count=64 done=1 park_code=0
stock_loader=PASS image=spare runtime_entry_cycle=48565709
lp_submit=PASS id=1 opcode=20 ioctl=8e dma=00100000 idb_full=1 odb_status=0 completion=PENDING
controller_received=PASS exact_64_bytes=PASS completion=UNMODELED
```

The Jx/Rx PRCB has its interrupt-table pointer at offset `0x10` and interrupt
stack at `0x1c`, as specified by the [Intel i960 Jx user's
manual](https://www.bitsavers.org/components/intel/i960/272483-001_Intel_i960_Jx_Microprocessor_Users_Manual_Sep94.pdf).
The vendored sim5 core used Kx offsets. Its interrupt-related accessors now
use the Jx/Rx offsets, and the reset shim retains the ROM's PRCB pointer.
At the bounded bridge stop, both images still point to the ROM PRCB and its
ROM interrupt table, and both retain an all-masked MU inbound interrupt mask
(`0xffffffff`). The stock firmware has enabled core interrupts and set
priority 30; the candidate has not. The stock runtime has not yet unmasked
the MU event in this exploratory run. A correct 80303 interrupt-controller
route, vector table relocation, and processor interrupt entry have yet to be
modeled. The core's `serviceInterrupt` remains a TODO. The host DMA address
is latched, but the i960 cannot yet read guest RAM at that address, and no
status DMA or host interrupt is generated. The physical POST failure remains
unexplained; the flash gate is unchanged and inconclusive.
