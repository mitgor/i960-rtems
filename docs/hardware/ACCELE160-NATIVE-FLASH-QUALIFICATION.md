# Native in-system flash qualification

Status 2026-11-20: the experimental writer has been cross-built and exercised
in the i960 interpreter with an opt-in flash model. On the stock Slot 5 spare,
two same-boot full reads matched, STOREIMAGE and independent staged readback
passed, but the single stock FLASHIMAGE command returned controller status 2
in less than a millisecond. After a cold boot, two new guarded full reads were
byte-identical to the pre-attempt stock image, so no flash byte was persistently
changed. The writer was not installed and is not qualified for native APPLY.
The reason for the stock FLASHIMAGE rejection is unresolved; do not retry it
without a new diagnosis. See
`artifacts/current/accele160-post-rejected-flash-20261120-1648696d/` and
`docs/hardware/ACCELE160-FLASH-STATUS-2-INVESTIGATION.md`.

## What the offline work establishes

- `flash_writer.c` sends Intel 28F008S3 byte-wide ID, status, erase, program,
  and read-array commands through an injected I/O interface. It writes only
  changed 64 KiB blocks within flash offsets `0x40000..0xbffff`.
- The updater checks whole-image base and target SHA-256 values before apply,
  verifies each changed block afterward, and now hashes all 1 MiB again to
  catch an unintended change outside those blocks. Any write or verification
  failure latches state 4, with no in-session retry or abort.
- The ordinary UPD1 build has no writer. Only
  `ACCELE160_FLASH_WRITER_EXPERIMENTAL=1` links the direct mapped-flash backend
  and advertises writer capability in UPD1 word 11.
- The actual C writer replayed a saved stock-to-native 1 MiB candidate through
  the S3 command model with an exact final byte comparison. The model does not
  represent card VPP, PCI/80303 write strobes, or wall-clock erase timing.
- Disassembly of two accepted, identical stock 6.00-05 runtime dumps shows
  the stock writer setting bit 3 in a board control shadow and writing it to
  `0xe0500000` before erase/program, then clearing it afterward. The byte
  sequence and S3 command anchors are checked by
  `host/accele160/flash/audit_stock_writer.py`. The experimental backend now
  gates each 64 KiB block using that register and reports writer result, S3
  status, and failing offset in UPD1 words 12–14. The physical effect of the
  register has not been measured.
- A cross-built experimental ROM passed RAM1 flash-ID probing and an end-to-end
  UPD1 stage, seal, and APPLY in the interpreter. The model confirmed a one-byte
  change at flash offset `0xb0000` and gate restoration. This is a simulated
  write, not evidence that the physical card will accept one.
- A clean build from the archived compiler, RTEMS library, and stock flash dump
  reproduced the emulator-tested image byte for byte. The image and source
  checksums are archived in
  `artifacts/current/accele160-experimental-writer-unqualified-20261120/`.
  Five compiled emulator fault scenarios and receipts are archived in
  `artifacts/current/accele160-s3-fault-matrix-20261120/`.

## Before flashing the experimental ROM

1. Boot with only the stock spare in Slot 5. Record its PCI identity, card
   serial, Linux boot ID, and two independent guarded full READIMAGE results.
   The reads must match byte for byte. Pack the candidate from that card's
   exact base image.
2. With the **stock firmware still installed**, determine the flash chip's
   VPP wiring or measure VPP at the chip with a high-impedance instrument.
   A successful stock FLASHIMAGE proves the stock routine can program, but
   does not prove that direct writes from the native runtime can. Check whether
   `0xe0500000` bit 3 actually enables the required write path and whether it
   is safe to read back directly.
3. Cross-build the writer-disabled RAM1 candidate and the experimental writer
   candidate. Verify their stage-two and RTEMS maps, image diff boundaries,
   stock descriptor preservation, emulator POST, and full S3 model replay.
   Do not use an old candidate hash after changing these sources.

## First card-side checks after installing a RAM1 image

1. Cold boot and confirm HP beep, Linux enumeration, PCI retry release, RTEMS
   `PASS`, UPD1 idle, and RAM1 idle. Upload and run the fixed return-value
   payload before any flash bus probe.
2. Build and run `flash_identify_payload.c` from RAM1. It issues only `FF`,
   `90`, and `FF` flash commands. Its `SID1` record must show manufacturer
   `0x89`, device `0xa6`, master lock 0, and mutable-block lock mask 0. Confirm
   read-array mode has been restored by comparing a known flash byte afterward.
   This is a command-path test, not a VPP measurement or erase test.
3. If the experimental writer image is installed, check UPD1 capability bit 0
   before staging. Stage and seal only a second per-card candidate that changes
   one known unused byte within a single mutable block; confirm its full image
   hash and protected regions offline. The first APPLY is a destructive spare
   experiment and requires a current, reviewed recovery image and programmer
   path.
4. After APPLY reports success, capture its state and both hashes. Fully power
   cycle. The HP must beep and reach Linux; verify the changed byte persists,
   RTEMS passes, and the flash image matches the target wherever the available
   read path can observe it. A zero command status alone is insufficient.

If ID, lock, VPP, direct write behavior, timeout, or any readback differs from
expectation, stop the native update experiment. Do not use a warm retry after a
partial erase/program result. The stock firmware FLASHIMAGE route remains the
known in-system method only while stock firmware is running.
