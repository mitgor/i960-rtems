# Bounded AcceleRAID board-byte probe

`probe.S` is a 52-byte operation-13 payload linked at `0xc0710000`. It reads
one byte from `0xe0400000`, the same `ldob` used at `feffd208` in the stock
reset block, writes it to the seventh result word and returns. The archived
binary has SHA-256
`1d33a4f2299bcdf6433f1aafe179180068b7e904c1ea49472e46ba87f2eb50fb`.
The ELF has no relocation records. No flash or persistent firmware change is
part of this probe.

`run_board_id.py` admits this exact binary twice through the existing
operation-13 handler. It pins the firmware, handler, payload and five command
module identities; requires two same-boot complete flash reads; checks the
card and driver BDF, stock descriptor and absent peer; and audits upload,
card digest, negative manifests, result, owner records, stage and loader page.
It restores the inbound translation and retains resources if a command's
completion is uncertain. It must run only on the accepted operation-13
firmware with the matching Linux command modules.

The [2026-10-25 capture](../../../artifacts/current/accele160-board-id-20261025/README.md)
reports `0x0b` twice on the original card after boot. Replay it offline with:

```sh
python3 host/accele160/board_id_probe/verify.py \
  artifacts/current/accele160-board-id-20261025
```

The captured value does not establish the power-on byte, behavior across
reset-register writes, or the value on the other physical card. The emulator
uses it only for an exploratory comparison.
