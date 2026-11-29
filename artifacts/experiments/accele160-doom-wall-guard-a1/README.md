# Accele160 Doom Wall-Guard A1

RC1 remains the physical-card baseline. This directory contains two independent RAM experiments. The RAM1 Doom II payload changes the wall renderer. The injection kernel changes the interrupt-stack guard and uses the exact RC1 Freedoom engine. Neither experiment has run on the card.

## Wall renderer

For aligned low-detail wrapping columns, load two texture indices before their colour lookups and store the two pairs of pixels at successive screen rows. Left-shifting the unsigned 16.16 phase and step by nine puts the original seven-bit wrapping index in bits 31–25. Unsigned addition preserves the original sequence through wraparound. The single-row tail uses the same index calculation. Clamped sprite posts and other destination layouts retain their original code. The compiled native engine has consecutive texture loads at offsets 0x50c64 and 0x50c68, then palette loads at 0x50c6c and 0x50c70 in the base-zero ELF.

| Input trace length | Doom II fewer instructions/frame | Freedoom fewer instructions/frame |
| ---: | ---: | ---: |
| 168 frames | 3.47% | 0.93% |
| 400 frames | 3.47% | 1.60% |
| 2,000 frames | 2.17% | 1.33% |

The comparisons used RC1, keys.txt / keys2.txt / keys3.txt, eight warm-up frames, the Jx cache model and 4 KiB WAD requests. Both WADs matched RC1’s 64-bit pixel hash at every frame on all three traces. Each of the three native engine builds passed 672 differential column cases, including odd counts, step wraparound, clamps, destination alignment and untouched surrounding bytes. Pairing loads alone increased instructions on all six traces. The high-bit phase variant is the packaged payload. The modeled Doom II saving was 0.06–0.16 ms/frame; the interpreter excludes PCI and the RAM1 staging loop. [Detailed comparison](replay.json)

## RTEMS interrupt-stack guard

DOOM_EXP_WORD_IRQ_GUARD=1 opts into comparing sixteen aligned words at each end of the active owner’s stack. A linker assertion checks base alignment. The old fault bit is ORed into the volatile flag only on corruption. The existing lifetime, stack-pointer, trace-control and drain checks still run. Disabling the switch reproduced the published RC1 kernel and staged image byte for byte.

The emulator executed the complete compiled switch_irq_leave function, including its callees, from a low-address relink of the kernel. Each build passed 532 cases across four owners: every guard byte individually damaged, adjacent non-guard bytes, clean exit, lifetime mismatch and saved trace-control mismatch. The tests also checked preservation of a pre-existing fault bit and the lifetime return count. With intact guards each owner's exit took **695 instructions in RC1 and 220 in A1**. These counts cover the exit function only. The combined kernel cache and prefetch register suite passed, and the linked candidate kernel had zero compiler condition-code hazard hits.

## Later hardware comparison

From a fresh boot of the RAM1-capable Slot 5 card run the [RC1 benchmark](../../current/accele160-doom-v43-rc1/README.md) first. On another fresh boot run:

```sh
sudo artifacts/experiments/accele160-doom-wall-guard-a1/benchmark.sh "/path/to/doom2.wad" "$HOME/doom-wall-a1-run1"
```

Keep the host, WAD, stationary MAP01 scene and 256-frame window identical. Compare frames 40–200, mean host stage-read time, frame checksums and clean STOP. Repeat RC1 to measure run-to-run variation. For the injection card, use this directory's prepare-rtems.sh with the previous verified injection bundle and a fresh output directory as in the RC1 guide. Compare interrupt-exit latency and dispatch behavior independently of renderer changes.

## Offline reproduction

Use separate study and output directories for each variant, following the [RC1 build recipe](../../current/accele160-doom-v43-rc1/rebuild/README.md). Keep the v43 flags. Before building the shared engine, apply [the two-row patch](../../../docs/research/i960-doom-offline-profiler/tools/rc1-wall-pairs.patch) after all-prototypes.patch. Apply [the phase refinement](../../../docs/research/i960-doom-offline-profiler/tools/rc1-wall-pairs-phase.patch) on top for A1. Build the native RAM1 runner with RC1's packaging steps. For the guard build use the updated doom_dma sources with the RC1 admitted engine identity, word-memory library, and the same RC1 kernel build switches plus DOOM_EXP_WORD_IRQ_GUARD=1.

For the focused [column test](../../../docs/research/i960-doom-offline-profiler/tools/wall_column_vectors.py), pass the packer's 10000.bin and the hexadecimal address of _doom_column_reg from 10000.elf. For the [IRQ exit test](../../../docs/research/i960-doom-offline-profiler/tools/kernel_irq_guard_test.py), relink the same objects and libraries in kernel build order using a copy of doom_dma/link.ld with 0xc07 replaced by 0x007. Export the binary as flat.bin and the sorted nm output as flat.sym; pass their containing directory to the test. This executes the linked function with synthetic owner records and a modeled read-only trace-control register. It does not reproduce interrupt arrival or nesting in real time.
