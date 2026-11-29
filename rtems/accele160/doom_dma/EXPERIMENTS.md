# Opt-in kernel experiments for exclusive AcceleRAID Doom

Date: 2026-11-29. **Experimental. Offline tested only: nothing here has run in the
project's emulator or on a card.** Every switch is off by default, and with all switches
off the kernel and engine images are byte-identical to the build before this change
(checked: kernel `483ccbb4…a98fc`, engine object `47c0eb29…`, same work path).

Background: [memory-system study](../../../docs/research/i960-doom-offline-profiler/MEMORY-SYSTEM-STUDY.md)
and [compiler bugs](../../../docs/research/gcc-i960-cc-clobber/README.md).

## The five experiments

| # | Switch | Where | What it does |
| --- | --- | --- | --- |
| 1 | `DOOM_EXP_ARENA_STACK=1` | `experiments.h`, `exp_stack.S`, three hook lines in `app.c` | Runs the Doom engine on a 64 KiB stack allocated from the data-cached arena instead of the RTEMS task stack at `c0730000`, which no cache template covers. |
| 2 | `ACCELE_EXP_DEFS=-DACCELE_EXP_WORD_MEM` when running `rtems/build.py` | `rtems/accele160/libc.c` | Word-at-a-time `memset` and `memcpy` for the kernel's libc. Unaligned or short calls keep the byte loop. |
| 3 | `DOOM_EXP_KERNEL_CACHE=1` | `experiments.h` | While the engine runs, moves logical memory template 0 from `c0000000`/4 MiB (parked firmware) to `c0700000`/512 KiB, so kernel data, interrupt stacks and task stacks are data-cached. Restores the stock template on exit. |
| 4 | `--cross PATCHED_PREFIX`, `ACCELE_EXP_HAZARD_SCAN=1`, optional `ACCELE_EXP_CFLAGS=-mno-leaf-procedures` | `build.sh` | Builds the kernel with the patched compiler and fails the build if the linked kernel contains the condition-code miscompile pattern. |
| 5 | `DOOM_EXP_BIU_PREFETCH=1` | `experiments.h` | While the engine runs, sets bit 0 of the bus-interface control register `0x1640` (instruction prefetch) if it is clear. Restores the old value on exit. |

All switches are environment variables read by `build.sh` (and by `rtems/build.py` for
number 2). `game/doom/play/accele160/build.py` passes them through and records them in
`persistent-build.json` as `experiments`, with `experiment_tested_on_card: false`.
`build.sh` writes `kernel/experiments.json`.

### Example

```sh
# RTEMS tree with the word memory routines (experiment 2), patched compiler (4)
ACCELE_EXP_DEFS=-DACCELE_EXP_WORD_MEM python3 rtems/build.py --work RTEMS_WORK \
  --profile accele160 --card-profile accele160 --cross PATCHED/bin/i960-coff-
# Engine and kernel with experiments 1, 3, 5 and the scan (4)
DOOM_EXP_ARENA_STACK=1 DOOM_EXP_KERNEL_CACHE=1 DOOM_EXP_BIU_PREFETCH=1 \
ACCELE_EXP_HAZARD_SCAN=1 python3 game/doom/play/accele160/build.py --work OUT \
  --archive artifacts/doom-m1-20261011/doomgeneric-source.tar.gz --newlib NEWLIB \
  --rtems-build RTEMS_WORK/accele160 --cross PATCHED/bin/i960-coff-
```

Each switch works alone. Enable them one at a time on hardware.

## How each one works, and what can go wrong

### 1. Arena stack

- Before the engine call the kernel allocates and pins a 64 KiB arena block, fills it
  with a pattern, and masks interrupts.
- It points the running task's interrupt-lifetime bounds (`life[slot].low/high`) at the
  block, because the timer interrupt checks that its frame lies inside them.
- `exp_call_on_stack` (seven instructions) sets the stack pointer and calls a thunk on
  the new stack. The thunk restores the caller's priority, calls the engine, and masks
  again before returning.
- Afterwards the old bounds and priority are restored, both 1 KiB guards are checked, the
  peak use is recorded in `exp_stack_peak`, and the block is released, before the
  existing check that no engine allocation remains.
- Fatal codes: `77e10` no block, `77e11` task not one of the four known or already inside
  an interrupt, `77e12` guard damaged or return value mismatch, `77e13` release failed.
- **Not tested offline:** a real timer interrupt and an RTEMS task switch while the
  engine is on the arena stack. The interpreter has no interrupts. This is the first
  thing to check in the emulator: `switch_fault` must stay 0 and `life[0].entries` must
  equal `life[0].returns` after a run.
- Guard checking sees only memory that was written. Register frames that never leave the
  on-chip register cache are invisible, so `exp_stack_peak` can under-report by up to
  eight frames. The timer interrupt's bounds check covers the stack pointer itself.
- In the interpreter Doom needs under 3 KB of stack (35 frames deep) over start-up and a
  2,000-frame play-through.

### 2. Word `memset`/`memcpy`

- For 8 bytes or more: byte steps to a word boundary, then words, then a byte tail.
  `memcpy` uses words only when source and destination have the same alignment.
- A 4 KiB aligned copy goes from 4,096 byte loads and 4,096 byte stores to 1,024 word
  loads and 1,024 word stores. With ECC on, each byte store is a read-modify-write.
- It changes `libc.o`, so it needs its own RTEMS tree. `memmove` forwards to `memcpy`
  when the destination is below the source; that stays correct with word steps.

### 3. Kernel region data cache

- Precondition checked at run time: template 0 reads exactly `c0000002`/`ffc00001`.
  Anything else is fatal `77e20` before any write.
- Sequence, mirroring the accepted template-1 code: disable template, invalidate the data
  cache, write address `c0700002`, write mask `fff80001`, invalidate, read back
  (`77e21`). Leaving reverses it (`77e22`, `77e23`) before the existing code restores and
  verifies template 1.
- `build.sh` refuses it without `DOOM_PRIVATE_CACHE_MAP=1`, and with `ACCELE_SERVICE` or
  `ACCELE_RUNTIME`, because the service page `c0775000` is host-written and would sit
  inside the cached range.
- Side effect: `c0000000–c03fffff` is uncached while the engine runs. That range then
  holds parked firmware and the host control page at `c000f000`, which the kernel only
  polls.
- **Risk to check on hardware:** any page in `c0700000–c077ffff` that the host writes
  while the engine runs would be read stale by the card. I found none for the Doom-only
  profile (inbound `c078b000`, outbound `c078d000` and staging `c078f000` are outside),
  but this is from reading the source, not from a trace.
- After a fatal exit the template is left moved, like template 1 today. Reset remains the
  only way back to stock firmware.

### 4. Patched compiler and scan

- The scan is `docs/research/gcc-i960-cc-clobber/tools/cc_hazard_scan.py` run on
  `kernel.elf`. Any hit fails the build.
- Results now: the stock-compiler kernel has no hit, and neither have the 21 kernel ELF
  files archived under `artifacts/current`. So the kernel is not known to be miscompiled
  today; the scan guards future changes.
- The kernel embeds the engine identity, so it is rebuilt for every engine image anyway.

### 5. Instruction prefetch

- Reserved bits set in `0x1640` is fatal `77e30` before any write. A register that does
  not take the value is `77e31`. On exit the register must still read "old value with
  bit 0 set" (`77e32`), then the old value is written back (`77e33`).
- If prefetch is already on, nothing is written.
- The stock boot block writes 2 (prefetch off). Whether the runtime later turns it on is
  not known; `exp_biucr_saved` in the kernel's data holds what was found.
- The prefetch buffer holds 16 bytes beyond the last fetch and is not compared with
  later stores. It is on only while the engine runs and is turned off (which invalidates
  the buffer) before any engine image is rewritten.

## What was tested offline

| Test | How to run | Result |
| --- | --- | --- |
| Default build unchanged | Build before and after at the same work path | Kernel and engine object byte-identical; RTEMS library members identical. |
| Policy code, native, address and undefined-behaviour sanitizers | `sh rtems/accele160/doom_dma/test_experiments.sh` | Pass: exact register-write and invalidation order both ways, every refusal code, stack bounds and priority order, guard damage at either end, peak tracking. |
| `libc.c` native, both variants, sanitizers | `sh rtems/accele160/test_libc.sh` | 11,212 cases, 0 failures each: every alignment pair, lengths 0–70, guard bytes, overlapping moves. |
| `libc.c` as i960 code in the interpreter | `tools/kernel_exp_target_tests.sh REPO TOOLCHAIN` | Same 11,212 cases, 0 failures, stock and patched compilers. |
| Stack trampoline as i960 code, synthetic callees | same script with an engine object and WAD | Depths 0, 10 and 300 return the same value as a direct call with the stack pointer restored; depths 600 and 5,000 overflow and stop with `77e12`. Both compilers. |
| Real Doom engine through the real trampoline | same script | 64 frames identical to direct entry; separately 2,000 frames identical to host-native for the baseline and the all-prototype engine. |
| Compiled kernel routines against modelled registers | `tools/kernel_exp_regs_test.py KERNEL_BUILD RTEMS_BUILD TOOLCHAIN` | 12 checks pass on the stock-compiler and patched-compiler kernels. |
| Full builds through `game/doom/play/accele160/build.py` | see example | Default, all experiments with the stock compiler, and all experiments with the patched compiler, `-mno-leaf-procedures` and the word-memory RTEMS tree all build; scans clean; kernel ends at `c071b9e0`, below the `c0724000` limit. |
| Patched-compiler engine from that build | interpreter | 168 frames identical to host-native. |

`tools/` is `docs/research/i960-doom-offline-profiler/tools/`.

## What was not tested, in the order to test it

Emulator first (Mac), then hardware with the usual full audits and paired flash reads.

1. **Default build** in the emulator: confirms the changed sources did not disturb the
   accepted path.
2. **Experiment 5 alone.** Smallest change. Expect identical frames. Check the emulator
   models `0x1640` as a read/write register; note the value found.
3. **Experiment 2 alone** (kernel libc). Expect identical behaviour everywhere.
4. **Experiment 1 alone.** Expect identical frames, `switch_fault == 0`, interrupt
   entries equal to returns, and a clean STOP, idle and rearm. On hardware compare the
   frame rate with the default.
5. **Experiment 3 alone**, then 1 and 3 together. The emulator probably does not model
   cache staleness, so it can only show that the register sequence runs and restores. On
   hardware, watch the host heartbeat, key input, WAD service and STOP: a stale read of a
   host-written page would show there first.
6. **Experiment 4:** repeat step 1 with the patched compiler (this is card session 1 of
   `docs/research/i960-doom-offline-profiler/CARD-SESSION-PLAN.md`).

Expected gains are modelled, not measured: about 1.5–2.8 ms per frame for the stack, and
unknown for the kernel cache and prefetch.

The [Wall-Guard A1 experiment](../../../artifacts/experiments/accele160-doom-wall-guard-a1/README.md) adds DOOM_EXP_WORD_IRQ_GUARD=1 to the RC1 switch set for a separate word-wide interrupt-stack guard comparison.
