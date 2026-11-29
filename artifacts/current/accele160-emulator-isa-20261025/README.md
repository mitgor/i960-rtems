# AcceleRAID 160 emulator ISA correction, 2026-10-25

Only saved images were used. The Linux x86-64 build host at `192.168.2.80`
compiled the local vendored sim5 adaptation with g++ 11.4; the resulting
`accele160-emu` SHA-256 was
`9cffd1e5e19f4543f01021c834402b3b604b460a316004b5b39e37eef4a8a4f8`.
The original card's stock image SHA-256 was
`0a951782a7ccd1855746ffeb3a1b64563287bc56e0dce77d63b79c71ec3b502a`;
its original-card native-ROM candidate SHA-256 was
`3f97745c76bd2d5e71a5ee143c9c9fec86bdb6a9d4a4b1202093eb944767909c`.
The spare stock and the exact candidate programmed to the failed spare have
SHA-256 values `fadd2b0f6ed9bb88d7c846edd235e5e222cbe3a990b694115c5fa66170e7a816`
and `6f16d71310d75937b5f3961b1faae81eab3258a29371c8505d788c50c545e3bd`.
All runs used an **exploratory** initial `0xe0400000` byte of 11, measured
only after boot on the original card. No PCI access or flash write occurred.

The first stock failure was an interpreter error: `chkbit` inverted its
condition code, so the clear ZIP1 literal-tree flag took the 256-symbol path
instead of the 64-symbol path. `chkbit` now follows Intel's Jx definition.
The interpreter also implements `cmpis`/`cmpos` for signed/unsigned low-16-bit
comparisons and corrects `cmpib`/`cmpob` to compare low eight bits. It also
corrects `scanbit`/`spanbit` to return the most significant matching bit,
as [Intel specifies](https://datasheets.chipdb.org/Intel/80960/manuals/48527606.PDF).
A synthetic reset-ROM microprogram passes all seven instruction cases.

The [stock loader gate](stock-loader-gate.txt) passed on both saved stock
images. The [original stock trace](stock-100m.txt) built
two 64-entry trees, computed the stored uncompressed CRC `d93addd1`, and
reached runtime entry `c004cf70` at cycle 48,565,709. It had no CPU fault
through the [100-million-instruction budget](stock-100m.txt), although
peripheral registers remain unmodeled and no host PCI device is present.

The [original candidate trace](candidate-3m.txt) reached stage two, copied 15,840 bytes,
and wrote the entering-RTEMS marker. The interpreter now saves the return IP
in the calling frame and uses the [Jx processor's 16-byte stack-frame alignment](https://www.bitsavers.org/components/intel/i960/272483-001_Intel_i960_Jx_Microprocessor_Users_Manual_Sep94.pdf);
the restored context reaches `__Thread_Handler` at `c0013bf0`. With the bit
scan corrected, RTEMS starts Init and its Worker. The pinned
[candidate scheduler gate](candidate-scheduler-gate.txt) passes for both the
original-card candidate and the [exact failed-spare candidate](spare-candidate-3m.txt):
64 worker iterations, `done=1`, PASS marker and zero-code park. The
[spare stock trace](spare-stock-60m.txt) also reaches the same runtime entry
and CRC. The shared x86 option ROM also passes a [QEMU entry smoke test on the
spare image](qemu-spare-smoke.txt), which does not supply the card's PCI device
or mailbox. These CPU-path results
do not explain the physical spare's pre-POST failure or qualify another flash
attempt; the host PCI/BIOS path remains unmodeled.
