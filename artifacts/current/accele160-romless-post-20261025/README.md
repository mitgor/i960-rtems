# Offline no-option-ROM POST probe, 2026-10-25

The previous native RTEMS spare image uses the unchanged Mylex x86 option
ROM. That ROM waits for controller behavior which the small RTEMS diagnostic
does not provide. The spare with that image failed before the host's normal
POST beep. This probe tests whether suppressing the option ROM can let a BIOS
continue, without touching a physical card.

`native-rom-spare-no-x86-rom.bin` is a 1 MiB offline variant made from the
exact failed-spare candidate (SHA-256
`6f16d71310d75937b5f3961b1faae81eab3258a29371c8505d788c50c545e3bd`).
It changes **only flash byte `0x30000`, from `0x55` to `0x00`**, invalidating
the x86 option ROM's `55aa` signature. Its SHA-256 is
`32e3a01ae4c6a3ebf3fb3a3677231f4306d055ab6f1cc5d19ea38f70fe6cc546`.
All i960 loader, RTEMS payload, trailer, card descriptor, and reset-block
bytes are identical to the earlier candidate. The
[builder](../../../rtems/accele160/native_rom/romless_variant.py) accepts
only that pinned input, and its tests verify the one-byte difference.

The [QEMU comparison](qemu-post-comparison.json) used the saved spare
candidate, patched QEMU's `1069:0050` PCI device, experimental SeaBIOS BCV
BDF handoff, and a boot sector that writes
`ACCELE160_BOOT_SECTOR_REACHED` to debug port `0x402`. Each run lasted eight
seconds:

| Emulated x86 ROM | Mylex BAR accesses logged | Test boot sector |
| --- | ---: | --- |
| Original valid `55aa` ROM | 4,096 (trace cap) | Not reached; SeaBIOS entered option ROM |
| One-byte-disabled ROM | 0 | Reached and executed |

The [i960 interpreter trace](romless-candidate-emu.log) for the exact
one-byte variant still reaches the RTEMS `PASS` report and its intentional
park at instruction 1,608,278. The interpreter exits with code 1 for that
self-loop, as it does for the original candidate. It uses the post-boot
board-ID-11 exploratory model; it does not validate cold-reset peripherals.

This is a strong **host-BIOS hypothesis test**, not proof of physical POST.
The SeaBIOS BDF behavior is an experimental patch; the PC's BIOS and the
card's expansion-ROM mapping may differ. The variant deliberately provides
no RAID BIOS service. Linux driver interaction with the native RTEMS image
is still untested. The existing flash tooling is pinned to the earlier
candidate SHA and rejects this new variant. **No flash is authorized or
attempted by this artifact.**
The remote PC reports a Hewlett-Packard `786G3 v03.15` BIOS dated
2010-10-29 and an HP `0B4Ch` board. That is not SeaBIOS; its handling of the
invalid option ROM has not been observed.

The artifact carries the **failed spare's descriptor**. It must not be used
as the image for the remaining spare. That card needs two fresh, matching
full-flash reads and a new image built from its own stock capture before any
physical experiment. Its BDF and flash identity are not yet known.

Reproduce the host comparison on the remote Linux build machine:

```sh
python3 /home/mit/accele160-emulator/emulator/qemu/test_romless_post.py \
  --qemu /home/mit/accele160-qemu/qemu-6.2.0/build/qemu-system-x86_64 \
  --bios /home/mit/accele160-seabios-mylex-safe/out/bios.bin \
  --image /home/mit/accele160-emulator/spare-candidate.bin --seconds 8
```
