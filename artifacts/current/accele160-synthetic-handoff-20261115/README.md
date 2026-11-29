# Stock option-ROM synthetic handoff, 2026-11-15

This local QEMU 6.2.0 experiment runs the saved stock AcceleRAID 160 x86
option ROM with the `1069:0050` virtual PCI function and the paused i960
interpreter. A modified SeaBIOS supplies the ROM's PCI BDF. No physical card
was accessed.

The ROM submits four hardware mailboxes in order: IOCTL `0x01` (512 bytes),
`0x11` (128 bytes), `0xd0` (128 bytes), and `0x2d` (512 bytes). The first two
match the Linux `myrs` definitions for controller info and health status;
the other two are observed ROM requests whose semantics are not established.
An **opt-in exploratory** QEMU property returns all-zero data, status zero,
the matching command ID, and the LP outbound doorbell for these exact
request lengths. DMA pointers and bus mastering are checked. The ROM
acknowledges each status and submits the next request. With these synthetic
replies, SeaBIOS reaches an IDE test boot sector, which writes
`ACCELE160_BOOT_SECTOR_REACHED` to debug port `0x402`.

The result is in [stock.json](stock.json), with [QEMU BAR/mailbox log](stock.qemu.log),
[i960 checkpoints](stock.emu.log), and [x86 ROM instruction blocks](stock.rom-trace.log).
The test asserts the boot-sector marker. The default model still leaves the
first mailbox pending; the coupled default test and PCI BAR test pass.

## Linux guest handoff

The same synthetic path booted the official
[Alpine Linux 3.24.4 virtual x86_64 ISO](https://dl-cdn.alpinelinux.org/alpine/v3.24/releases/x86_64/alpine-virt-3.24.4-x86_64.iso)
through SeaBIOS and the stock Mylex option ROM. The downloaded 67 MiB ISO
matched the publisher's SHA-256:
`157d353f8e54252cad2d9812a0d56bb7fa2231fc154a110e1d180d7480ef8b4f`.
The [published checksum file](https://dl-cdn.alpinelinux.org/alpine/v3.24/releases/x86_64/alpine-virt-3.24.4-x86_64.iso.sha256)
was downloaded alongside the ISO.
The 110-second TCG run reached `localhost login:` on both
[serial output](alpine.serial.log) and the [VGA screenshot](alpine-login.png).
Its [QEMU result](alpine.json), [BAR/mailbox log](alpine.qemu.log),
[i960 checkpoints](alpine.emu.log), and [ROM trace](alpine.rom-trace.log)
show the same four synthetic completions. Guest RAM was 512 MiB. The guest
booted from an IDE CD-ROM; this does not demonstrate that a Linux `myrs`
driver has initialized a functional emulated RAID controller.

The zero-filled replies do **not** show that the stock i960 firmware can
consume or complete a mailbox. The interpreter still logs
`completion=unmodeled`, and its MU receive/command dispatch is not reached.
The QEMU handoff is also not a test of the HP Z400 BIOS or the physical
pre-beep failure. Linux boot success here depends on invented controller
information and does not qualify a firmware image for flashing.

Reproduce with the patched QEMU binary, interpreter, saved flash image, and
experimental SeaBIOS image:

```sh
python3 rtems/accele160/emulator/qemu/test_synthetic_handoff.py \
  --qemu /path/to/qemu-system-x86_64 \
  --emulator /path/to/accele160-emu \
  --image /path/to/stock-1MiB.bin \
  --bios /path/to/bios.bin --seconds 12 \
  --output /tmp/accele160-synthetic-handoff.json
```

For the Alpine run, add `--linux-iso /path/to/alpine-virt-3.24.4-x86_64.iso`
and use `--seconds 110`. The harness switches to a 512 MiB guest, records
serial/VGA output, and asserts the Alpine login prompt.

The next stock-fidelity milestone is to make the i960 interpreter receive
the first `0x01` request and write its own DMA payload, status, and doorbell.
The host-side synthetic path supplies a control case for that work. Testing
the Linux `myrs` driver will need real controller behavior for driver
initialization rather than four invented replies.
