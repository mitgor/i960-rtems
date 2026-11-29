# LP initialization doorbell trace, 2026-10-25

The saved Linux `myrs` LP path calls
[`DAC960_LP_ack_hw_mbox_status`](../accele160-ping-handler-20261016/myrs.c)
at the start of `DAC960_LP_hw_init`. That writes `0x02` to BAR0 offset
`0x20`, the LP inbound-doorbell register, before checking initialization
progress. The saved stock firmware's subsequent wait reads i960 local
doorbell `0x1320` until bit 1 is set; its nearby console string is
"Waiting 4 Mylex Driver". These independent host and firmware paths support
a provisional LP ACK-status to local doorbell-bit-1 mapping.

The QEMU probe now forwards a guest write of `0x02` at BAR0+`0x20` to the
running i960 model's inbound doorbell. In the coupled qtest, host PCI
command writes release stock's first wait and the LP ACK-status write
releases the bit-1 wait. Neither release uses a direct test-socket `H` or
`D` command. The mapping has not been independently confirmed on the live
card and is not a complete MU implementation.

The test replayed LP ACK-status followed by the first 64-byte
`SET_MEM_MBOX` request from guest RAM. Both saved stock and native RTEMS
images received the exact request; no completion was fabricated. After 20
million further stock instructions, the firmware had passed the gate, the
boot marker, and the next-stage branch without a CPU fault, but the MU mask
remained `0xffffffff` and doorbell bits 0 and 1 remained pending. The next
routine includes a calibrated delay with literal `5,000,000` and runtime
calibration `81`, explaining why this instruction bound was insufficient to
reach a later MU handler.

A longer **450-million-instruction** step passed that delay and entered the
firmware's event loop near `c004d070`, without a CPU fault. The gate, console
return, boot-marker comparison, and next-stage branch were each observed once.
The MU unmask was not observed; local mask remained `0xffffffff`, inbound
doorbell was `3`, and modeled status was `7`. The request is still pending.
The delay is called from `c002db4c`, immediately after loading the literal
`0x004c4b40` (5,000,000); the calibrated delay word was `0x51` (81). This
bounded run does not show a stock command handler or DMA/status completion.

```text
pci_functions=PASS bridge=8086:2962 raid=1069:0050 command_mirror=PASS
stock_lp_init_ack=PASS gate_exits=1 doorbell_bit1=HOST_POSTED
stock_after_450000000: doorbell=00000003 status=00000007 mask=ffffffff
gate-exits=1 console-return=1 boot-marker=1 next-stage=1 unmask=0
```

This is an offline model result. No PCI writes or flash changes were made
on the physical card.
