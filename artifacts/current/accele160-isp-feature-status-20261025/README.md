# Stock ROM ISP feature/status diagnostic replay, 2026-10-25

This is an **offline emulator experiment** with the saved stock AcceleRAID
160 ROM and an experimental SeaBIOS/QEMU bridge. No physical card was changed.
The emulator does not execute the QLogic ISP12160 RISC firmware, process an
IOCB, or emulate a SCSI bus reset. Every response described below is opt-in.

With the prior bounded ISP setup responses enabled, acknowledging the exact
observed `0x004a` SET FW FEATURES request (MB1=`0x16`, MB2=`0x30`) advances
stock to `0x001f` GET FIRMWARE STATUS. The
[450-million-instruction trace](stock-rom-feature-450m-emu.log) shows the
request pending and a later repeat of ISP setup. The host x86 option ROM has
submitted its 512-byte `GET_CTLR_INFO` mailbox request, but it receives no
completion. The [QEMU result](stock-rom-feature-450m.json) retains doorbell
`3`, status `7`, and inbound mask `0xffffffff`.

The [call-site trace](stock-rom-feature-status-call-20m-emu.log) identifies
`c006d340`, with one input word and three output words. In the
[stock runtime disassembly](../accele160-timer-interrupt-20261025/stock-runtime-c006b000.dis),
the caller at `c006d35c` reads output MB2 and stores it at
`0xc049828c + 2 * channel`. Thus simply returning mailbox success with stale
MB1/MB2 would corrupt state. The generic Linux
[QLogic ISP command table](https://kernel.googlesource.com/pub/scm/linux/kernel/git/ralf/linux/+/refs/tags/linux-2.6.7-bk9/drivers/scsi/qlogicisp.c)
confirms the command and its `1`-input/`3`-output shape, but does not provide
the correct ISP12160 response values.

For branch discovery only, `--explore-isp-status-zero` explicitly sets both
output words to zero. The [20-million-instruction trace](stock-rom-status-zero-20m-emu.log)
then reaches `0x0030` SET INIT SCSI ID with MB1=`7`. A further exact,
prerequisite-gated `--explore-isp-init-id-ack` yields
[the next request](stock-rom-init-id-20m-emu.log): `0x0018` BUS RESET with
MB1=`1`. These are diagnostic hypotheses, not validated device behavior.
The command names follow the same Linux source. The [host result](stock-rom-init-id-20m.json)
still has no controller-info completion.

The direct mailbox guard test passes, including rejection of status and
initiator-ID requests without the prior setup. ISA, timer-register, timer
interrupt, and secondary-PCI regression tests pass. The remaining gate is
actual ISP RISC/SCSI behavior and the 80303 MU completion path. No result in
this replay establishes a bootable native ROM or raises spare-flash readiness
to 80%.
Because the native RTEMS diagnostic parks without servicing the x86 option
ROM's controller-info command, a BIOS wait on that request is one plausible
explanation of the spare's pre-beep hang. The current sequential QEMU replay
cannot prove that this is the physical cause; it establishes only that the
required completion is absent in the model and native diagnostic.

To reproduce the last diagnostic run on the remote host:

```sh
python3 /home/mit/accele160-emulator/emulator/qemu/test_option_rom_coupled.py \
  --qemu /home/mit/accele160-qemu/qemu-6.2.0/build/qemu-system-x86_64 \
  --emulator /home/mit/accele160-emulator/emulator/build/accele160-emu \
  --image /home/mit/accele160-emulator/spare-stock.bin \
  --bios /home/mit/accele160-seabios-mylex-safe/out/bios.bin \
  --seconds 5 --step-on-ack --allow-post-init-traffic \
  --explore-stock-isp-config --explore-isp-feature-ack \
  --explore-isp-status-zero --explore-isp-init-id-ack \
  --post-step-cycles 20000000
```
