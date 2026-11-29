# Slot 5 stock spare: native writer installation attempt

Boot ID `48e3bca2-1670-45bd-b136-a9b35d92301f`, one AcceleRAID 160 in
Slot 5 (`0000:37:09.1`), peer Slot 6 absent. The checksum-pinned `myrsread`
first bind passed and reported stock firmware 6.00-05.

Two guarded full selector-9 READIMAGE captures, `read0/` and `read1/`, returned
identical 1 MiB bytes, SHA-256
`0ca0f4b6dd08d2f71102c6dbb174dfd1b151bce53f943bc571f66a85c9d6e943`.
Both had status 0, residual 0, and unchanged DMA guards.

`writer-candidate-unqualified.bin` was packed from these exact stock bytes,
with the cross-built experimental stage two and RTEMS payload. Its SHA-256 is
`50a4d7da197fa2beb2b9f7836f2c06237822ef03c0aee2b9034f2e2a0c79ca64`.
Packing preserved the stock reset block, x86 option ROM, diagnostics, and
descriptor. The compiled emulator replay passed against this exact image
(`per-card-emulator-apply.json`). The stock-versus-candidate early-model
comparison remained inconclusive at the existing board-model boundary.

`preflight.json` passed. Stock STOREIMAGE completed with status 0; an
independent guarded full READIMAGE of the staging area matched the candidate
byte for byte (`stage/`, `staged-readback/`).

**One FLASHIMAGE command was issued. It returned controller status 2,
residual 0, and `elapsed_ms=0`.** The wrapper stopped without releasing or
unloading `flash_image.ko`; no second FLASHIMAGE command was issued. The card
still responded to PCI configuration and its stock driver on that boot. The
record is in `flash/`, including the final debug status, kernel log, and PCI
configuration. The PC was then told to power off. The subsequent cold boot and
two new guarded full-flash reads are recorded in
`artifacts/current/accele160-post-rejected-flash-20261120-1648696d/`.
They were byte-identical to the pre-attempt stock image: no flash byte was
persistently changed, and the experimental writer was not installed.

The rejection occurred before the previously observed roughly 36-second
erase/program phase. In the accepted stock runtime disassembly, the routine
that calls the low-level erase/program writer stores status 22 when that writer
fails; this run returned status 2 instead. That supports an earlier rejection
path but did not establish the persistent contents until the cold read. Its
cause is unknown. Do
not retry FLASHIMAGE in the same boot or assume the experimental on-card writer
has been installed.
