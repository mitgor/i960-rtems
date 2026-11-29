# Mylex legacy option-ROM callback gate, 2026-10-25

This is an **offline** stock-versus-failed-spare replay. The stock image is
SHA-256 `fadd2b0f6ed9bb88d7c846edd235e5e222cbe3a990b694115c5fa66170e7a816`;
the exact failed candidate is
`6f16d71310d75937b5f3961b1faae81eab3258a29371c8505d788c50c545e3bd`.
No physical card was accessed or programmed.

The earlier QEMU test had a false-positive entry check: `0xc0003` is the VGA
option ROM. The Mylex PCI ROM is loaded at **`0xcb000`** and enters at
`0xcb003`. The corrected locator identifies its `PCIR` vendor/device fields
in guest memory even after the ROM changes its `55aa` header. The normal
SeaBIOS run executes only [12 Mylex blocks](stock-mylex-trace.txt) and makes
zero BAR0 accesses ([result](stock-corrected.json)).

The [CPU-register excerpt](legacy-bcv-registers.txt) explains the early
exit. On the legacy boot callback, the Mylex ROM calls PCI BIOS function
`B102` for `1069:0050`; the call returns `BX=0x29` while the callback has
`AX=0`. The ROM masks the function bits, compares the slot BDF with its
incoming argument, and branches to its return path. SeaBIOS passes zero to
legacy boot callbacks. This explains the emulator's zero-access result; it
does **not** show what the HP BIOS passes on the physical PC.

For the experiment, [this narrow SeaBIOS patch](../../../rtems/accele160/emulator/qemu/seabios_mylex_bcv.patch)
passes the discovered PCI BDF to a legacy callback only when its `PCIR` identity
is `1069:0050`. It was applied to the QEMU 6.2.0 bundled SeaBIOS source and
built with `config.seabios-128k`, `make olddefconfig`, then
`make -j4 PYTHON=python3`. The saved [experimental BIOS](bios.bin) is SHA-256
`8c484e1baeede956ea585e1d96217263a892881b21eded2b6cda90615191248f`.
Neither flash image was modified.

With that BIOS, the stock and candidate x86 ROMs both execute 132 blocks and
perform the same first five BAR0 writes: IRQ mask `0xff` at `0x34`, zeroes to
the mailbox pointer at `0x10`, `0x14`, `0x18`, and ACK-status `0x02` at `0x20`.
The [stock](stock-mylex-bdf.json) and [candidate](candidate-mylex-bdf.json)
results capture these accesses. In the coupled interpreter test, both set the
local PCI command words to `0x107` and inbound doorbell bit 1. The
[stock run](stock-coupled-bdf.txt) advances to `next-stage=1` at `0xc001c1fc`;
the [candidate run](candidate-coupled-bdf.txt) remains at its RTEMS PASS park
`0xc0010030`. The existing candidate deliberately does not implement the
stock mailbox/boot protocol, so this difference is expected. There is still
no complete POST model or controller command completion.

An additional opt-in live-coupling run steps one million i960 instructions
*during* the ROM's ACK-status write. The [stock](stock-coupled-live-ack.txt)
and [candidate](candidate-coupled-live-ack.txt) results preserve the same
five BAR writes and the same respective i960 states. No further ROM BAR
access is observed in that two-second run. A subsequent five-second run
[reaches an LP mailbox submission](../accele160-rom-mailbox-20261025/README.md)
with both images. This closes the earlier timing gap at that one doorbell
but does not yet model ongoing concurrent execution.

Reproduce with the saved images and the custom QEMU build:

```sh
python3 qemu/test_option_rom_coupled.py \
  --qemu /path/to/qemu-system-x86_64 --emulator build/accele160-emu \
  --image /path/to/spare-stock.bin --bios /path/to/bios.bin \
  --expected-step-ip c001c1fc
python3 qemu/test_option_rom_coupled.py \
  --qemu /path/to/qemu-system-x86_64 --emulator build/accele160-emu \
  --image /path/to/exact-failed-candidate.bin --bios /path/to/bios.bin \
  --expected-step-ip c0010030
```

Add `--step-on-ack` to either command for the opt-in live-coupling run.

The next emulator milestone is to implement and validate the ROM-facing
status/command handshake against stock behavior, then use it as a gate for a
candidate. These results do not clear another physical flash.
