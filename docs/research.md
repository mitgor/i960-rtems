# Research and evidence map

These experiments remain useful even when they are not the current deployment.
Read each report's observed result and limitations; “next” in an old report is
not today's backlog. [Current findings](../CURRENT-FINDINGS.md) and dated
acceptance reports take precedence.

The [Intel i960 document library](reference/intel-i960/README.md) contains verified
downloaded manuals and their hashes. [Source acquisition and toolchain assessment](research/I960-SOURCE-ACQUISITION-20261129.md)
records what was obtained and what remains unproven.

## i960 toolchain, CPU identity and source research (2026-11-29)

- [GCC 3.3.6 i960 compiler bugs: reproduction, patches and affected code](research/gcc-i960-cc-clobber/README.md): stock GCC 3.3.6 reproduces the `R_PointOnSide` hardware failure offline; a 13-line `i960.md` patch fixes it and five more miscompiled Doom functions. A second bug drops the high word of some 64-bit constants on 64-bit build hosts. Not yet built into the toolchain or run on a card.
- [Offline profiling of the i960 Doom engine](research/i960-doom-offline-profiler/README.md): the linked AcceleRAID play image runs in an interpreter with per-function instruction, load, store and cache-miss counts. Patched-compiler frames equal host-native frames; the stock compiler reproduces the four known differing pixels, traced to `r_main.o`. A cost model fitted to the card's `cache_bench` timings says the frame is memory-bound; compiler flags move it by about 2%. Includes a 17-variant flag table, link-order, on-chip data RAM and paired-store experiments, and a proposed calibration kernel set. [Proposed card sessions](research/i960-doom-offline-profiler/CARD-SESSION-PLAN.md) lists builds, expected results and decision rules. [Memory-system study](research/i960-doom-offline-profiler/MEMORY-SYSTEM-STUDY.md) reads the RM/RN and Jx manuals and the stock boot block: ECC, SDRAM rows, bus-interface write merging and prefetch, exact data-cache rules. Offline only.
- [i960 external sources](research/I960-EXTERNAL-SOURCES.md): catalogue of external repositories, Intel and Mylex documents, mailing-list threads, patents and archive sites found during the 2026-11 research, with order numbers, mirrors and an access status for each link. Most links were seen in search results only and were not opened.
- [Complete i960/AcceleRAID research report](research/I960-RESEARCH-20261129.md): the AcceleRAID 160 is an 80960RS (package marked 960RS100; firmware register format agrees), not an 80303; the GCC i960.md missing condition-code clobbers behind the `R_PointOnSide` miscompile; toolchain, RTEMS and document sources with links. Offline firmware tools: [i960-cpu-type-tools](research/i960-cpu-type-tools/). Per-card identity and register provenance: [PROCESSOR-IDENTITY](hardware/PROCESSOR-IDENTITY.md). Search-only claims are marked; no hardware was accessed.

## Stock firmware and our code together

- [Reset mode 0 investigation](firmware/MODE0.md): original ambition and actual boot constraints.
- [Postinit loader](loader/POSTINIT-LOADER.md), [stock-preserving hook](loader/STOCK-PRESERVING-HOOK.md), [DRAM hook audit](loader/DRAM-HOOK-AUDIT.md): candidate execution paths and memory-ownership limits.
- [Live execution handoff](loader/LIVE-EXECUTION-HANDOFF.md), [flash fetch](loader/ROM-FETCH-LIVE.md), [ROM handler steps 3](loader/ROM-HANDLER-STEP3.md) and [4](loader/ROM-HANDLER-STEP4.md): RAM dispatch and post-startup flash execution proofs.
- [Programmed hook](firmware/FIRMWARE-PROGRAMMED.md) and [RAM runtime](loader/SOFTWARE-LOADER.md): accepted path to applications after boot.
- [Autonomous RTEMS](../artifacts/rtems-web-autonomous-20261011/README.md): timer-driven RTEMS while preserving the stock service path.
- [Resident RTEMS](../artifacts/notes/rtems-residentnet-20261011.md): later owned execution, distinct from firmware coexistence.

## Memory, interrupts and networking

- [Integrated early plan](rtems/DEVELOPMENT-PLAN.md), [preemption and DMA plan](rtems/RTEMS-PREEMPTION-DMA-PLAN.md).
- [Large RAM](../artifacts/notes/rtems-large-ram-20261012.md), [resident uploads](../artifacts/notes/rtems-resident-upload-20261012.md), [segmented loader](../artifacts/notes/segmented-loader-20261012.md).
- [DMA research](../artifacts/dma-research-20261011): preserve the Mylex↔host-RAM↔NIC work and direct-device questions; it is not an accepted direct-NIC driver.
- [Recovery entry](firmware/SSH-RECOVERY-ENTRY.md), [serial setup](firmware/SERIAL-RECOVERY-SETUP.md), [programming recovery](firmware/PROGRAMMING-RECOVERY.md): hypotheses and boundaries, not a recovery acceptance claim.

## Doom progression

| Stage | Preserved report |
| --- | --- |
| Engine/toolchain and RAM budget | [M1](../artifacts/doom-m1-20261011/README.md) |
| Deterministic native reference | [determinism](../artifacts/notes/doom-determinism-20261012.md) |
| Runtime/libc, shared ownership | [runtime](../artifacts/notes/doom-runtime-20261012.md), [shared arena](../artifacts/notes/doom-shared-20261012.md) |
| Relocation, entry and lifetime | [relocation](../artifacts/notes/doom-relocate-20261012.md), [entry](../artifacts/notes/doom-entry-20261012.md) |
| Host WAD batching | [batch](../artifacts/notes/doom-batch-20261012.md) |
| Startup and checkpoint localization | [startup](../artifacts/notes/doom-startup-20261013.md), [checkpoints](../artifacts/notes/doom-checkpoints-20261013.md), [height](../artifacts/notes/doom-height-20261013.md) |
| Comparison/compiler workaround | [side fix](../artifacts/notes/doom-sidefix-20261013.md), [ACK follow-up](../artifacts/notes/doom-sidefix-ack-20261013.md) |
| Global shutdown and replay | [shutdown](../artifacts/notes/doom-shutdown-20261013.md) |
| Verified visible browser frames | [visible](../artifacts/notes/doom-visible-20261013.md) |

The raycaster's [project guide](../game/raycaster/README.md) links its transport
and queue experiments. Keep those results for future optimization, while the
current user priority is interactive Doom rather than another isolated benchmark.
