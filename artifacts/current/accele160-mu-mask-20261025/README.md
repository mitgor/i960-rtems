# Inbound MU mask gate, 2026-10-25

Offline test of saved AcceleRAID 160 stock firmware on the remote Linux host.
No physical PCI or flash operation was performed.

The emulator now exposes a read-only bridge query `Q` for the local inbound
message unit's `IISR & ~IIMR`. This is the status left unmasked by the MU;
the 80303 interrupt router, XINT line, and i960 interrupt entry are still
unmodeled. The query makes that boundary explicit instead of implying that a
pending doorbell has reached the CPU.

The local MU test showed:

```
inbound_mu=PASS message_words=PASS doorbell=PASS status_clear=PASS mask_gating=PASS cpu_step=PASS completion=PENDING
inbound_mu_mask=ffffffff
checkpoint cpu-interrupt-state prcb=feffdd20 table=feffd910 priority=30 enabled=1
```

With doorbell status bit 2 pending, the query returned zero under reset
`IIMR=0xffffffff`, returned `4` after clearing mask bit 2, and returned zero
again after the doorbell was cleared. Re-masking did not erase pending status.

The coupled QEMU/stock replay of Linux `myrs`'s first `SET_MEM_MBOX` command
then ran 20 million instructions after submission:

```
lp_submit=PASS id=1 opcode=20 ioctl=8e dma=00100000 idb_full=1 odb_status=0 completion=PENDING
controller_received=PASS exact_64_bytes=PASS completion=UNMODELED
stock_after_20000000=doorbell:00000003 status:00000007 mask:ffffffff delay-calibration:00000051 unmasked-status:00000000
```

The existing 450-million-instruction trace reached the stock event loop but
also left `IIMR=0xffffffff` and the request pending. The new query confirms
why the modeled MU cannot currently raise this request past its mask. It does
not establish the cause of the missing firmware unmask, and it does not model
the CPU interrupt handler, guest DMA read, or mailbox completion. The native
ROM flash gate remains inconclusive.

The register names and addresses are given by Intel's
[80303 initialization guide](https://www.bitsavers.org/components/intel/i960/80303/273395-005_80303_IO_Processor_Prog_Guide_and_Initialization_200104.pdf).
