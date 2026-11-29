# Option-ROM mailbox submission, 2026-10-25

This is an offline QEMU/SeaBIOS/i960-emulator replay of the saved stock and
exact failed-spare images. No physical card was accessed or programmed. The
custom [SeaBIOS gate](../accele160-bcv-gate-20261025/README.md) passes PCI BDF
`0x29` to the Mylex legacy callback. Stock image SHA-256 is
`fadd2b0f6ed9bb88d7c846edd235e5e222cbe3a990b694115c5fa66170e7a816`;
candidate SHA-256 is
`6f16d71310d75937b5f3961b1faae81eab3258a29371c8505d788c50c545e3bd`.

The harness now sends QEMU stderr to a file. Previously, the unread stderr
pipe filled under repeated BAR polling and blocked QEMU, making a longer run
look like a controller stop. The [stock](stock.json) and [candidate](candidate.json)
five-second replays both execute 231 Mylex ROM blocks and show the same LP
transaction: program DMA pointer `0x0009f120` at BAR0+`0x10`, write `0x01` to
IDB at BAR0+`0x20`, and poll ODB/status at `0x2c`/`0x2e`. QEMU reads the
64-byte mailbox from guest RAM by PCI DMA. Its bytes are identical:

```text
7f0020100002000096f309000000000000000040400100000000000000000000e0f3090000000000000200000000000000000000000000000000000000000000
```

The request has ID `0x7f`, opcode `0x20`, and IOCTL `0x01`. Linux's
[DAC960 V2 definitions](https://raw.githubusercontent.com/torvalds/linux/master/drivers/scsi/myrs.h)
identify those opcodes as `IOCTL` and `GET_CTLR_INFO`. The captured mailbox
requests 512 bytes of controller information, with scatter/gather destination
`0x0009f3e0` and segment length 512. The new
[decoded stock](stock-decoded.json) and [decoded candidate](candidate-decoded.json)
results assert those fields against the actual ROM submission. The
[stock QEMU log](stock-qemu.log) and [candidate QEMU log](candidate-qemu.log)
show 4,096 BAR accesses each, at which point the diagnostic trace limit is
reached; that count is **not** the total number of accesses. The ROM keeps
polling with zero status in the logged tail. The
[stock interpreter log](stock-emu.log) records the submitted request with
`completion=unmodeled`. The candidate [log](candidate-emu.log) records the same
request. Stock first advances after ACK to `0xc001c1fc`; the existing RTEMS
candidate remains at its intentional `0xc0010030` park.

After QEMU stopped, a further [five million stock i960 instructions](stock-post5m-test.txt)
advanced execution into the QLogic delay path without a fault or a mailbox
completion. This is a sequential diagnostic step, not concurrent host/card
execution. It does not prove that the physical stock firmware would leave the
mailbox pending. The emulator currently has no controller command handler,
completion DMA, IRQ, or validated timer/peripheral behavior at this point.
An additional [one-million-instruction candidate step](candidate-post-test.txt)
remains at `0xc0010030`, as expected for that candidate's park loop.

The immediate emulator milestone is to observe the stock firmware consuming
this request under a faithful interrupt/peripheral model, then reproduce its
status mailbox and host notification. Until stock reaches and completes this
same transaction, the replay cannot qualify another spare flash.

Reproduce the host-side replay with the saved images, patched SeaBIOS, QEMU
probe, and interpreter binaries:

```sh
python3 rtems/accele160/emulator/qemu/test_option_rom_coupled.py \
  --qemu /path/to/qemu-system-x86_64 \
  --emulator /path/to/accele160-emu \
  --image /path/to/spare-stock.bin --bios /path/to/bios.bin \
  --seconds 5 --step-on-ack --allow-post-init-traffic \
  --post-step-cycles 5000000
```
