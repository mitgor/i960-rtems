# Offline profiling of the i960 Doom engine: compiler options, caches and memory

[RC1 follow-up using the Intel and RTEMS source library](RC1-LIBRARY-FOLLOWUP.md) covers wall-column load scheduling, frame staging, interrupt-stack guards and the heap-placement replay.

Date: 2026-11-29. Everything here was done offline in a sandbox. No card was accessed,
nothing was flashed, and no builder in the repository was changed. The tools, patches
and result files are in [`tools/`](tools/) and [`results/`](results/).

Related: [GCC i960 compiler bugs](../gcc-i960-cc-clobber/README.md),
[research report](../I960-RESEARCH-20261129.md),
[external sources](../I960-EXTERNAL-SOURCES.md),
[processor identity](../../hardware/PROCESSOR-IDENTITY.md).

## 1. Main results

1. **The real AcceleRAID play engine now runs offline.** The project's linked i960 image
   (`doom-platform.o`, built by the unmodified `game/doom/build.py` and
   `runtime/platform/build.py`) boots and renders in an interpreter, entered through
   `doom_engine_entry()` with the project's own runtime API. It gives exact instruction,
   load, store and call counts per function and per render phase, plus cache models.
   A 168-frame scripted walk takes about 15 seconds.
2. **The known native/card pixel differences are caused by the GCC condition-code bug.**
   With the patched compiler, the i960 engine matches the host-native build on all 168
   frames, pixels and palette. With the stock compiler, 93 of 168 frames differ, starting
   with exactly four pixels at (140–141, 91–92). Replacing only `r_main.o` with the
   patched compiler's object removes every difference. `r_main.c` holds
   `R_PointOnSegSide`. This was a hypothesis in the earlier report; it is now reproduced
   offline, but not yet on a card. In high detail the stock build differs in seven
   pixels, again the number the repository records, and the patched build matches.
3. **Frame time is dominated by memory access, not by instruction count.** A cost model
   fitted to the card's own `cache_bench` timings puts a plain instruction at about 1.2
   cycles, a cached load at about 8, an uncached load at about 35 and a store at 7 to 17
   (10 ns cycles). For the view the card was timed on it predicts walls 23–30 ms,
   planes 14–17 ms and masked 6.5–7.8 ms; the card measures 27.5, 14.5 and 6.0. It also
   reproduces the uncached-map timings (52, 25 and 14.5 ms). Under this model roughly
   80% of the frame is load and store cost.
4. **Compiler optimization level barely matters.** `-Os`, `-O2` and `-O3` are within 2%
   of each other in instructions per frame. `-funroll-loops` on the hot files saves 5%.
   The best flag-only combination saves 7% of instructions, which the model turns into
   about 2% of frame time. All patched-compiler variants render identical frames.
5. **Three changes look more valuable than any flag**, by the model:
   - Moving 44 scalar globals (256 bytes) into the processor's on-chip data RAM. They take
     28% of all loads and 17% of all stores in a frame.
   - Writing each low-detail wall pixel pair with one 16-bit store. This removes 15% of all
     stores and keeps frames identical.
   - Fixing the link order. The same code produces 2,200 to 6,600 instruction-cache
     misses per frame depending only on object order, and the current order is the worst
     of the five tried.
   With every prototype and flag together (v37, section 6.11) a frame has 49% fewer
   stores, 45% fewer calls, 23% fewer instructions and 17% fewer loads, with frames
   identical to host-native on all three walks. The model gives 32.4–37.3 ms against
   40.1–49.5 ms. Read misses fall only 4%, and they are the largest single cost.
6. **Two findings about the toolchain itself:**
   - With `-std=gnu99`, GCC 3.3.6 does not inline `R_ColumnIndex` (a `static inline`
     per-pixel helper). Builds without `--fast-columns` make a real call per pixel.
   - In the project's ELF toolchain, leaf procedures are never entered with `bal`. Every
     call is a full 8-byte `callx`, and each of the 192 leaf procedures pays three extra
     instructions for an entry it never uses.
   - A third backend bug, harmless today: 131 of 173 leaf procedures in Doom would return
     to the wrong place if they were ever entered through that `bal` entry.

7. **The compiler bug changes gameplay, not only four pixels.** On a second, 400-frame
   walk with firing and door use, every patched build still equals host-native on all
   400 frames. The stock build matches on 24 frames; from about frame 109 the views
   differ by tens of thousands of pixels.
8. **Real profile-guided optimization works with this GCC but gains little.** The
   interpreter collects GCC's arc counters and writes its `.da` files; a second build
   with `-fbranch-probabilities` renders identical frames. Instructions are unchanged
   and taken branches fall by 10–29%.

9. **The leaf-procedure bug has a fix, and with it a new optimization.** A 21-line patch
   to `i960.c` makes leaf procedures return correctly through their `bal` entry (test
   suite with forced `bal` entry: 464 → 629 passing). A post-link rewrite of `callx`
   into `bal` then removes 38% of call/return pairs per frame, with identical frames.
10. **The recommended flags are clean in GCC's execution tests.** Six flag sets
    including `-funroll-loops` and `-mno-leaf-procedures` show no new failure. With libc
    headers available 646 of 694 tests pass; the rest are harness limits, 80-bit long
    double, or generic GCC 3.3 behaviour.

Nothing above has been measured on a card. Section 8 lists what the model cannot tell.

## 2. The offline profiler

### 2.1 What it runs

| Item | Value |
| --- | --- |
| Engine | Built by `game/doom/build.py` with the AcceleRAID play options (`--fast-render --fast-columns --wide-screen-copy --point-side-o0 ...`), card profile `accele160`. |
| Platform | Built by `runtime/platform/build.py` with the options `play/accele160/build.py` uses (`--low-detail --direct-frame --no-fnv ...`). Private newlib 1.11.0 and libgcc are linked in. |
| Image | `doom-platform.o`, relinked at `0x100000`. Entry `doom_engine_entry()`. |
| Runtime API | A `doom_runtime_checkpoint` structure whose callbacks (`allocate`, `release`, `ticks_ms`, `read`, `owner`, `wait_ms`, `stopping`, `mark`) are host hooks. No libc is emulated. |
| Clock | Virtual: `wait_ms(n)` advances time by `n`. The host-native harness uses the same rule. |
| Input | A key script delivered through `mark(101)`: forward from frame 12, turns at frames 40, 80 and 118 ([`tools/keys.txt`](tools/keys.txt)). |
| WAD | `freedoom1.wad` from the Ubuntu package `freedoom_0.13.0-1`, sha256 `5920dd3f…dc8cd`. This is not the project's pinned file (sha256 `7323bcc1…e703d` from `freedoom-0.13.0.zip`). The main runs were repeated with the pinned file and give the same frames and the same per-frame counts (section 3.4). |
| Window | 168 frames; counters cover frames 9–168. Start-up (140.7 million instructions before the first frame) is excluded. |

### 2.2 Tools

| File | Purpose |
| --- | --- |
| [`tools/i960fast.py`](tools/i960fast.py) | i960 interpreter tuned for PyPy (about 20 million instructions per second). Per-address execution counters, data-cache and instruction-cache models, register-cache model, call watchpoints. Same instruction semantics as `i960mini.py`. |
| [`tools/doomrun.py`](tools/doomrun.py) | Loads the image, provides the runtime API, runs the key script, and writes a JSON profile: per function, per render phase, per data symbol. |
| [`tools/variant.sh`](tools/variant.sh) | Builds one engine and platform variant and profiles it. |
| [`tools/all-prototypes.patch`](tools/all-prototypes.patch) | All builder and source prototypes in one patch (section 2.4). |
| [`tools/build-flag-overrides.patch`](tools/build-flag-overrides.patch) | Makes the two builders read optimization flags from environment variables. Applied only to a scratch copy. |
| [`tools/compare.py`](tools/compare.py) | Compares variants against a reference: frame equality and per-frame metrics. |
| [`tools/native_dump.py`](tools/native_dump.py) | Runs the host32 build of the same engine with the same key script and dumps its frames. Derived from `play/test_native.py`. |
| [`tools/callgraph.py`](tools/callgraph.py) | Static call graph of the engine object from `objdump -dr`. |
| [`tools/calib.py`](tools/calib.py), [`tools/cb.c`](tools/cb.c) | Counts instructions and misses for the card's existing `cache_bench` kernels. |
| [`tools/prepare_card_sessions.sh`](tools/prepare_card_sessions.sh) | Builds the session 1 and session 2 engine images with the project's own AcceleRAID builder and prints their admission sizes ([CARD-SESSION-PLAN.md](CARD-SESSION-PLAN.md)). |
| [`tools/calib2_record.h`](tools/calib2_record.h), [`tools/calib2_decode.py`](tools/calib2_decode.py) | Frame-trailer recorder for the calibration kernels and its decoder (section 9). |
| [`tools/calib2.h`](tools/calib2.h), [`tools/c2.c`](tools/c2.c), [`tools/run2.py`](tools/run2.py) | A proposed second calibration kernel set (section 9). |
| [`tools/host_call_tracer.c`](tools/host_call_tracer.c), [`tools/host_call_analyze.py`](tools/host_call_analyze.py) | Host call trace and register-cache model. |
| [`tools/intram_scan.py`](tools/intram_scan.py) | Finds firmware instructions that address the on-chip data RAM. |
| [`tools/column-pair-and-regargs.patch`](tools/column-pair-and-regargs.patch) | Prototypes of the paired 16-bit column store (section 6.6) and register-passed column arguments (section 6.7). |
| [`tools/segloop_locals.py`](tools/segloop_locals.py) | Prototype that keeps the wall loop's globals in locals (section 6.7). Enabled by `DOOM_SEGLOOP_LOCALS=1` after the overrides patch. |
| [`tools/bal_rewrite.py`](tools/bal_rewrite.py) | Post-link rewrite of leaf calls into `bal` in the relocatable image (section 6.2). Needs the leaf-return compiler fix. |
| [`tools/span-align.patch`](tools/span-align.patch) | Prototype of span alignment (section 6.11). |
| [`tools/pgo.sh`](tools/pgo.sh) | Two-pass profile-guided build (section 6.8). |
| [`tools/leafbal_leaf.c`](tools/leafbal_leaf.c), [`tools/leafbal_caller.s`](tools/leafbal_caller.s), [`tools/leafbal_run.py`](tools/leafbal_run.py) | Test showing that a leaf procedure entered with `bal` returns wrongly (section 6.2). |
| [`tools/keys2.txt`](tools/keys2.txt) | Key script of the second walk (turning, firing, door use). |

### 2.3 Reproducing

Requirements: the three toolchains from
[`gcc-i960-cc-clobber/tools/build_*.sh`](../gcc-i960-cc-clobber/tools/), `pypy3`,
`gcc-multilib`, newlib 1.11.0 source, and a `freedoom1.wad`.

```sh
# 1. scratch copy of the builders with flag overrides
mkdir -p tree/artifacts/doom-m1-20261011 && cp -r game loader card_profiles tree/
cp artifacts/doom-m1-20261011/doomgeneric-source.tar.gz tree/artifacts/doom-m1-20261011/
(cd tree && patch -p1 < ../docs/research/i960-doom-offline-profiler/tools/build-flag-overrides.patch)
# 2. one variant (variant.sh expects the scratch layout described at its top)
./variant.sh v1-patched2 patched2
DOOM_BASE_OPT=-O2 DOOM_PS_OPT=-O2 ./variant.sh v3-allO2 patched2
# 3. compare
python3 compare.py var/v1-patched2.json var/v*.json
```

Both builders call `i960-elf-size` from a fixed path or from the toolchain's `bin`
directory. A symlink to the binutils `size` is enough.

### 2.4 Applying the prototypes

[`tools/all-prototypes.patch`](tools/all-prototypes.patch) is every source and builder
change in one patch against `game/doom` (eleven files). It applies to a clean
checkout with `patch -p1`. With no option set, the patched builders produce
byte-identical `.text` and `.data` to the unmodified builders, so it is opt-in.
Options are environment variables read by `game/doom/build.py`:

| Variable | Effect |
| --- | --- |
| `DOOM_BASE_OPT`, `DOOM_HOT_OPT`, `DOOM_PS_OPT`, `DOOM_MFLAGS`, `DOOM_DEFS` | Optimization level for the engine, for the hot files, for `r_point_side.c`; extra `-m` flags; extra `-D` flags. |
| `DOOM_DEFS=-DDOOM_COLUMN_PAIR` | Paired 16-bit column stores (section 6.6). |
| `DOOM_DEFS=-DDOOM_SPAN_ALIGN -DDOOM_SPAN_LOWLOOP` | Span alignment and the dedicated low-detail span loop (section 6.11). |
| `DOOM_DEFS=-DDOOM_SCREEN_QUAD`, `-DDOOM_COLUMN_PREFETCH` | Four-word screen copy and column source prefetch (section 6.14). Not part of v37. |
| `DOOM_COLUMN_REGARGS=1` with `-DDOOM_COLUMN_REGARGS` | Column arguments in registers (section 6.7). |
| `DOOM_SEGLOOP_LOCALS=1` | Wall-loop locals (section 6.7). |
| `DOOM_DIRECT_ARGS=1` (needs the two above) | Wall and span parameters as arguments (section 6.11). |
| `DOOM_INLINE_FIXEDMUL=1` | Inline `FixedMul` (section 6.11). |
| `DOOM_VISPLANE_ALIGN=1` | Word-aligned visplane arrays (section 6.11). |
| `DOOM_STNUM_SKIP=1` | Status-bar numbers redrawn only on change (section 6.11). |
| `DOOM_PGO=gen` / `use` | Profile-guided two-pass build (section 6.8). |
| `PLAT_OPT` (platform builder) | Optimization level for the platform and private newlib. |
| `PLAT_DEFS=-DDOOM_CALIB2` (platform builder) | Calibration kernels, one case per frame (section 9). |

The patch is a research vehicle. A real integration would turn these into builder
options and add them to the build record and admission hashes.

### 2.5 Validation

- The interpreter's instruction semantics passed 629 of 694 GCC torture tests earlier.
- The rendered frame is a correct Freedoom E1M1 view
  ([`results/interpreter-frame6.png`](results/interpreter-frame6.png)).
- With the patched compiler, all 168 interpreter frames equal the host-native frames
  byte for byte, pixels and palette. That exercises the whole renderer, game logic,
  private newlib and soft-float code.
- The cost model's prediction for two phases matches card measurements (section 4.2).

## 3. The pixel differences: reproduced and located

Evidence: [`results/pixel-difference-proof.json`](results/pixel-difference-proof.json).

| Comparison over 168 frames | Identical frames | First difference |
| --- | ---: | --- |
| Host-native vs i960 built with the **patched** compiler | 168 | none |
| Host-native vs i960 built with the **stock** compiler | 75 | frame 1: four pixels at (140,91), (141,91), (140,92), (141,92); palette equal |
| Stock build with only `r_main.o` from the patched compiler | 168 | none |
| Stock build with only `p_maputl.o` from the patched compiler | 75 | unchanged |
| Stock build with only `p_sight.o` from the patched compiler | 75 | unchanged |

- The repository records the card's differences as "four known native pixel differences"
  in low detail and 6–8 pixels within x 139–141, y 90–92 in high detail. The offline
  difference is inside that region.
- Later frames in the walk differ by 4 to 242 pixels, so the error is not limited to the
  start view.
- `R_PointOnSide` is not the cause here: it is compiled separately at `-O0` in both
  builds. The remaining miscompiled function in `r_main.c` is `R_PointOnSegSide`.
- Removing the `-O0` workaround with the **stock** compiler breaks rendering badly
  (1.55 million instructions per frame instead of 0.85 million, no frame identical).
  With the **patched** compiler, `R_PointOnSide` at `-Os` or `-O2` gives identical frames.

### 3.1 A second walk: the divergence grows

Evidence: [`results/walk2-results.json`](results/walk2-results.json). 400 frames with
turning, firing (key 163) and door use (key 162); 393 distinct frames.

| Build | Frames identical to host-native (of 400) |
| --- | ---: |
| Stock compiler, current flags | 24 |
| Patched compiler, current flags | 400 |
| Patched, flags-only best (v15) | 400 |
| Patched, flags-only best without leaf procedures (v16) | 400 |
| Patched, paired stores + unroll + `-O2` + fast memory (v14) | 400 |
| Patched, wall loop with locals (v17) | 400 |
| Patched, register-passed column arguments (v18) | 400 |
| Patched, all source prototypes and flags (v19) | 400 |
| Patched, flags-only best with PGO | 400 |

For the stock build the median number of differing pixels per 50-frame block is
4, 116, then 41,000–47,000 from the third block on. A difference that large means the
view itself has moved, so player or world state has diverged.

Swapping patched objects into the stock build on this walk isolates the cause:

| Patched objects in an otherwise stock build | Frames identical to host-native (of 400) |
| --- | ---: |
| `r_main.o` | 95 |
| `r_main.o`, `p_sight.o` | 122 |
| `r_main.o`, `p_maputl.o` | 336 |
| `r_main.o`, `p_maputl.o`, `p_sight.o` | 400 |

So three objects matter, and they are the ones the static scan flagged:
`r_main.o` (`R_PointOnSegSide`), `p_maputl.o` (`P_PointOnLineSide`,
`P_PointOnDivlineSide`) and `p_sight.o` (`P_DivlineSide`). The collision code in
`p_maputl.o` causes the large divergence.

Consequence: a card built with the stock compiler cannot be expected to track a native
reference once gameplay involves collisions and line-of-sight tests.

### 3.2 A 2,000-frame random play-through

[`tools/keys3.txt`](tools/keys3.txt) is a seeded random script of 596 key events:
moving, turning, strafing, firing, using doors, changing weapons and toggling the
automap. The host-native run produces 1,249 distinct frames
([`results/walk3-results.json`](results/walk3-results.json)).

| Build | Frames identical to host-native (of 2,000) |
| --- | ---: |
| Stock compiler | 634 |
| Patched compiler, current flags | 2,000 |
| Patched compiler, all prototypes and the `bal` rewrite (v33, v35 and v37) | 2,000 |
| The same plus the four-word screen copy, with and without column prefetch (section 6.14) | 2,000 |

### 3.3 High detail

The same comparison with the platform built without `--low-detail`
([`results/high-detail.json`](results/high-detail.json)), 168 frames of the first walk:

| Build | Frames identical to host-native |
| --- | ---: |
| Stock compiler | 74 |
| Patched compiler | 168 |
| Patched compiler, all prototypes of section 6.11 | 168 |

The stock build's first frame differs in seven pixels. The repository records seven
(6–8) differing pixels for high-detail card frames.

In high detail the all-prototype build executes 1,013,090 instructions per frame
against 1,234,110 (−18%), with 20% fewer stores and 37% fewer calls; the model gives
51.4–61.3 ms against 58.3–70.7 ms.

A later high-detail build with every prototype to date (v37's set plus the four-word
screen copy and the column prefetch of section 6.14), run with the pinned WAD, also
equals host-native on 168/168 frames: 1,033,526 instructions, 96,710 stores and 9,000
calls per frame, model 50.4–60.1 ms.

Not shown: that a card built with the patched compiler behaves the same.

### 3.4 Repeat with the pinned WAD

The pinned `freedoom-0.13.0.zip` (sha256 `3f9b264f…88f59`, the hash `run_profiles.py`
checks) was downloaded from the Freedoom release page late in this work. Its
`freedoom1.wad` is four bytes shorter than Ubuntu's build. Repeating the main runs with
it ([`results/pinned-wad.json`](results/pinned-wad.json)):

- Every frame hash equals the earlier run with Ubuntu's file, for the stock build, the
  patched build and the full prototype build (v37), on the 168-frame and 400-frame walks
  and the static view.
- Per-frame counts in the measured window are identical to the last digit (848,277
  instructions for the patched build, 656,723 for v37).
- Patched and v37 frames equal host-native on 168/168 and 400/400. The stock build
  matches on 75/168 and 24/400, with the same four pixels differing from frame 1.
- Start-up differs slightly: 74,110,179 instructions and 5,043 reads of 4 KiB before
  the first frame, against 74,104,560 and 5,045 with Ubuntu's file.
- Over 64 frames of the static view the pinned file gives 5,045 reads (two more arrive
  after the first frame). That is exactly the count the repository records for the
  card's 64-frame baseline.

So the results in this document hold for the pinned WAD.

The remaining runs were repeated later, with the same outcome
([`results/pinned-wad.json`](results/pinned-wad.json)):

| Run with the pinned WAD | Frames identical to host-native | Same frame hashes as the earlier run |
| --- | ---: | --- |
| High detail, stock compiler | 74 of 168 (seven pixels differ from frame 1) | yes |
| High detail, patched compiler | 168 of 168 | yes |
| PGO build, current flags | 168 of 168 | yes |
| PGO build, best flags | 168 of 168 | yes |
| 2,000-frame walk, stock compiler | 634 of 2,000 | — |
| 2,000-frame walk, patched compiler | 2,000 of 2,000 | — |
| 2,000-frame walk, all prototypes (v37) | 2,000 of 2,000 | — |

The PGO builds were not regenerated; their existing images were rerun.

## 4. Where the frame time goes

### 4.1 Counts per frame (patched compiler, current play options)

Source: [`results/baseline-patched-profile.json`](results/baseline-patched-profile.json).

| Quantity | Per frame |
| --- | ---: |
| Instructions | 848,277 |
| Loads | 170,844 |
| Stores | 94,209 |
| Data-cache read misses (4 KB direct mapped, per-word valid) | 46,495 |
| Instruction-cache misses (16 KB two-way) | 6,562 |
| Calls | 11,478 |
| Register-cache spills (8 frames) | 60 |

| Phase | Instructions | Loads | Read misses | Stores |
| --- | ---: | ---: | ---: | ---: |
| BSP and walls | 371,492 | 78,898 | 16,162 | 50,098 |
| Planes | 326,921 | 51,572 | 14,149 | 22,958 |
| Masked | 69,386 | 20,704 | 3,757 | 7,942 |
| Everything else in the frame | 80,650 | 19,670 | 12,428 | 13,211 |

Top functions by instructions: `doom_span` 202,231; `doom_column_c` 162,693;
`FixedMul` 60,715 (3,794 calls); `R_RenderSegLoop` 55,152; newlib `memset` 49,130
(30 calls, a byte loop); `R_MapPlane` 32,716; `doom_screen_copy` 24,009.

90% of executed instructions are in 20 functions totalling 9.9 KB of code. 99% are in
about 19 KB.

### 4.2 A cost model fitted to the card

The card's `cache_bench` results
(`artifacts/current/cache-baseline-20261018/comparison.json`) give times for eight fixed
loops. Running the same loops in the interpreter gives their instruction, load and store
counts ([`results/cache-bench-counts.json`](results/cache-bench-counts.json)).

| Case | Card time | Instructions | Loads | Stores | Cycles per iteration |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 register xorshift | 125 ms | 10.49 M | 0 | 0 | 11.9 for 10 instructions |
| 1 1 KiB read, warm | 130 ms | 4.23 M | 1.05 M | 0 | 12.4 for 4 instructions |
| 2 4 KiB read | 255 ms | 12.58 M | 1.05 M | 0 | 24.3 for 12 instructions |
| 3 64 KiB sequential read | 565 ms | 17.83 M | 1.05 M | 0 | 53.9 for 17 instructions |
| 4 320-byte stride read | 590 ms | 16.78 M | 1.05 M | 0 | 56.3 for 16 instructions |
| 5 64 KiB word copy | 570 ms | 4.19 M | 1.05 M | 1.05 M | 54.4 for 4 instructions |
| 6 64 KiB word clear | 110 ms | 3.15 M | 0 | 1.05 M | 10.5 for 3 instructions |

What follows from this, taking one cycle as 10 ns:

- **Plain instructions cost about 1.2 cycles** on average (case 0).
- **A cached load costs about 8 cycles** in these loops (cases 1 and 2). All of these
  loads use the scaled-index addressing mode, so this number may include an
  addressing-mode cost. The data cannot separate the two.
- **An uncached load costs about 35 cycles** (cases 3 and 4).
- **The cache appears to validate one word per miss, not a 16-byte line.** Sequential
  reads (case 3) and strided reads (case 4) cost the same per load. With line fills,
  case 3 would have been about four times cheaper per load. The model therefore counts
  misses per word.
- **A store costs about 7 cycles** when stores are sequential (case 6) and about 17 when
  they alternate with uncached reads elsewhere (case 5).

Applied to the Doom counts for the same view the card was timed on (static start
view, frames 12–31; [`results/static-view-textured.json`](results/static-view-textured.json),
[`results/model-validation.json`](results/model-validation.json)). "Uncached" is the
card's earlier stock memory map, where the Doom arena was not covered by the data
cache; the model treats every load as a miss there.

| Phase | Model, store = 7 | Model, store = 17 | Card |
| --- | ---: | ---: | ---: |
| Cached: BSP and walls | 23.3 ms | 29.8 ms | 27.5 ms |
| Cached: planes | 14.2 ms | 17.0 ms | 14.5 ms |
| Cached: masked | 6.5 ms | 7.8 ms | 6.0 ms |
| Uncached: BSP and walls | 45.9 ms | 52.4 ms | 52.0 ms |
| Uncached: planes | 25.2 ms | 28.1 ms | 25.0 ms |
| Uncached: masked | 14.6 ms | 15.9 ms | 14.5 ms |
| Cached: planes in flat mode | 4.0 ms | 4.9 ms | 2.4 ms |

- The model was fitted only to the seven `cache_bench` loops. These seven phase times
  were not used in the fit, so this is an independent check in two cache regimes.
- Planes and masked drawing agree with the low store cost within 0.5 ms, which is the
  resolution of the card's figures.
- Walls need a store cost of about 13 cycles to match in both regimes. Wall columns
  store at a 320-byte stride and spans store sequentially, so strided stores appear to
  cost about twice as much as sequential ones.
- Flat planes are overestimated by about 2 ms.
- The card figures are from `CLAUDE.md` and the clip-copy and flat-plane evidence
  (10 ms clock, averaged). The static view gives the same frames and counts with the pinned WAD.
- **A change the card found to be worthless is also worthless in the model.** The card
  measured `--fast-clip-copy` at 27.5 ms for walls with and without it. The model gives
  23.0–29.5 ms with it against 23.2–29.7 ms without: 0.2 ms, below the card's
  resolution ([`results/clip-copy-check.json`](results/clip-copy-check.json)).
- The card's two screen copies are a further check (section 6.14).
- An unconstrained least-squares refit on these seven rows is ill-conditioned (it
  gives negative costs), so the `cache_bench` values are kept.

For the 160-frame walk used in the rest of this document the model gives 40.1–49.5 ms
per frame: BSP and walls 17.2–22.2, planes 12.7–15.0, masked 3.7–4.5, the rest
6.5–7.8 (screen copy 3.5–4.3; card 3.0).

Under the model the frame splits roughly as follows: non-memory instructions 16–20%,
cached loads about 20%, uncached loads 30–37%, stores 15–30%.

### 4.3 Which data misses

Per frame: 28,971 misses in the zone and other heap data (textures, level data, screen
buffer, WAD cache), 14,583 in static data, 682 on the stack.

In static data the largest are `visplanes` 1,293, `drawsegs` 1,102, `columnofs` 1,069,
`ylookup` 716, `xtoviewangle` 653, then the plane caches (`cachedheight`, `spanstart`,
`cachedystep`, `cachedxstep`, `cacheddistance`, `yslope`) at 260–500 each. 94 scalar
globals of 16 bytes or less account for 4,567.

Inside the two pixel kernels the misses are almost all texture reads, not colormap
reads: per frame 5,367 against 603 in columns and 6,257 against 722 in spans
([`results/kernel-read-misses-by-instruction.json`](results/kernel-read-misses-by-instruction.json)).
`R_MapPlane` misses on nearly every table lookup (`finesine`, `cachedheight`, `yslope`
and the three other per-row caches), about seven per span. `R_RenderSegLoop` misses on
`finetangent` and `xtoviewangle` once per column. With a cache that validates single
words, packing those tables together would not help.

A 64×64 flat is 4,096 bytes, the size of the whole data cache. Each span sweep can evict
everything else, so the next `R_MapPlane` reloads its globals from SDRAM.

## 5. Compiler experiments on the whole engine

Source: [`results/variants-table.txt`](results/variants-table.txt),
[`results/variants-summary.json`](results/variants-summary.json). "Same" is the number
of frames identical to the patched baseline, which equals host-native.

| Variant | Same | Instructions | Loads | Stores | D-miss | I-miss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| v0 stock compiler, current flags | 75 | 850,703 | 171,452 | 94,531 | 46,648 | 6,677 |
| v1 patched compiler, current flags | 168 | 848,277 | 170,844 | 94,209 | 46,495 | 6,562 |
| v2 `R_PointOnSide` at `-Os` | 168 | 846,936 | 169,921 | 93,725 | 46,921 | 6,524 |
| v3 whole engine `-O2` | 168 | 846,835 | 165,473 | 93,712 | 47,009 | 2,349 |
| v4 v3 + `-mno-leaf-procedures` | 168 | 833,375 | 165,473 | 93,712 | 46,487 | 6,375 |
| v5 v3 + platform and newlib `-O2` | 168 | 830,606 | 165,266 | 92,883 | 46,642 | 2,582 |
| v6 v1 + `--fast-memory` | 168 | 831,850 | 170,627 | 93,368 | 46,520 | 6,601 |
| v7 v3 + `-mno-complex-addr` | 168 | 1,029,093 | 167,224 | 93,722 | 46,987 | 4,135 |
| v8 v3 + `-mcode-align` | 168 | 846,835 | 165,473 | 93,712 | 48,071 | 2,784 |
| v9 hot files `-O3` | 168 | 847,686 | 170,844 | 93,648 | 46,985 | 2,661 |
| v10 hot files `-O2 -funroll-loops` | 168 | 805,304 | 170,844 | 94,209 | 46,743 | 3,151 |
| v11 stock compiler, whole engine `-O2` | 75 | 847,125 | 165,543 | 93,769 | 47,031 | 2,348 |
| v12 stock compiler, `R_PointOnSide` at `-Os` | 0 | 1,548,034 | 356,542 | 121,552 | 100,256 | 9,118 |
| v13 v1 + paired column stores (source change) | 168 | 849,400 | 170,844 | 80,368 | 46,562 | 3,918 |
| v14 v13 + unroll + all `-O2` + `--fast-memory` | 168 | 796,626 | 165,266 | 79,042 | 48,123 | 4,042 |
| v15 flags only: unroll + all `-O2` + `--fast-memory` | 168 | 787,632 | 165,266 | 92,883 | 47,553 | 4,159 |
| v16 v15 + `-mno-leaf-procedures` | 168 | 774,173 | 165,266 | 92,883 | 49,533 | 2,899 |
| v17 v1 + wall loop with locals (source change) | 168 | 842,804 | 163,717 | 93,137 | 47,314 | 6,562 |
| v18 v1 + register-passed column arguments (source change) | 168 | 839,294 | 166,353 | 89,718 | 46,095 | 2,539 |
| v19 v16 + paired stores + wall locals + register arguments | 168 | 772,095 | 155,564 | 73,479 | 46,882 | 3,134 |

Reading the table:

- **Correctness.** Every patched-compiler variant renders the same 168 frames. That
  includes `-O2` everywhere, `-O3` and unrolling on the hot files, and no `-O0`
  workaround. It is one workload, not a proof.
- **Optimization level.** `-O2` over `-Os` for the whole engine changes instructions by
  0.2% and loads by 3%. The hot files are already at `-O2`.
- **`-funroll-loops`** on `r_bsp.c`, `r_plane.c`, `r_draw.c` and `column.c` removes 5% of
  instructions. It does not change loads or stores.
- **`-mno-leaf-procedures`** removes 1.6% of instructions (section 6.2).
- **`-mno-complex-addr`** adds 21% instructions for the same loads. It could only pay if
  the scaled-index mode costs several extra cycles on this core. Section 9 proposes the
  measurement that would decide this.
- **`-mcode-align`** changes nothing in instruction count.
- **`--fast-memory`** (word `memset`/`memcpy` in the private newlib) removes 2% of
  instructions. The AcceleRAID play build does not pass it today.
- **I-miss and D-miss move with layout**, not with the flag itself. Compare v3 and v4:
  same loads and stores, I-misses 2,349 against 6,375 (section 6.5).

Model estimate: v15 is 39.2–48.5 ms against 40.1–49.5 ms for v1, about 2%.
v14 is 38.6–46.5 ms, about 4–6%. v19 is 37.0–44.4 ms, about 8–10%.

## 6. Other findings

### 6.1 `static inline` is not inlined with `-std=gnu99`

`game/doom/bounded_column.h` defines `R_ColumnIndex` as `static inline`. With
`-std=gnu99`, GCC 3.3.6 refuses to inline it at `-Os`, `-O2` and `-O3`
(`-Winline`: "inlining failed"). With `-std=gnu89` it is inlined.

- Cause: the inliner's size estimate exceeds its default limit in C99 mode. A function
  with three `return` statements inside a block is enough.
- Fixes that work: `__attribute__((always_inline))` on the function, or
  `-finline-limit=10000`, or `--param max-inline-insns-single=3000`.
- Scope: across all Doom sources `-Winline` reports only this function (five call
  sites) and two cold ones in `i_scale.c`.
- Effect: in a build without `--fast-columns`, each wall and sprite pixel makes a real
  `callx`. A host call trace at high detail counts 49,092 such calls per frame out of
  69,371 calls in total
  ([`results/host-call-trace-model.json`](results/host-call-trace-model.json)).
  With `--fast-columns` only the translated-column paths still call it.
- This probably explains much of the earlier "specialized C columns: +10.9%" result.

### 6.2 Leaf procedures never use `bal` in the ELF toolchain

GCC enables leaf procedures and tail calls at `-O2` and at `-Os`. A leaf procedure gets
two entries: a `call` entry that loads a return label into `g14`, and a `bal` entry.
The COFF and b.out linkers convert `callx` to `bal` for such targets. The ELF linker
does not, and `-mlink-relax` is rejected by the ELF assembler.

Checked on a three-function test and on the real engine:

- The engine has 192 leaf entries and 3,164 `callx` sites. None is a `bal` to a leaf
  entry. The 58 `bal` decodes in the disassembly are constant tables (`tantoangle`,
  `gammatable`), not code.
- Every direct call is the 8-byte `callx`. The 4-byte `call` is never produced.
- A leaf procedure entered by `callx` executes three extra instructions
  (`lda`, `mov g14`, `mov 0,g14`).
- `FixedMul` is a leaf procedure with 132 call sites and 3,794 calls per frame.

**The `bal` entry is also broken in this GCC.** A leaf procedure moves the return
address from `g14` to another register and should end with `bx (gN)`. When the
function's last block simply falls off the end, GCC 3.3.6 emits only the `ret` label.
Entered by `call`, that is correct. Entered by `bal`, the `ret` pops the caller's
frame and control returns to the caller's caller.

- In Doom, 131 of 173 leaf procedures at `-Os` end this way (127 of 170 at `-O2`),
  `FixedMul` among them.
- Test: [`tools/leafbal_leaf.c`](tools/leafbal_leaf.c) called through `bal` from
  [`tools/leafbal_caller.s`](tools/leafbal_caller.s) returns 118 instead of 119 in the
  interpreter; the caller's instruction after the `bal` never runs.
- It has no effect on the project today because nothing uses the `bal` entries.
- It rules out a post-link rewrite of `callx leaf` into `bal leaf.lf`, and it would
  matter with a COFF or b.out toolchain and `-mlink-relax`.

`-mno-leaf-procedures` removes the dead entry code and this hazard.

**Fix and rewrite.** [`gcc-3.3.6-i960-leafproc-return.patch`](../gcc-i960-cc-clobber/gcc-3.3.6-i960-leafproc-return.patch)
emits the missing `bx (gN)` when the end of a leaf procedure is reachable.

| GCC execution tests, 694 total | `-Os` | `-O2` |
| --- | ---: | ---: |
| Previous patched compiler, normal calls | 629 pass | 629 pass |
| With the fix, normal calls | 629 pass | 629 pass |
| Previous patched compiler, every leaf call forced through `bal` | 464 pass | 467 pass |
| With the fix, every leaf call forced through `bal` | 629 pass | 629 pass |

With the fix, `doomrun.py --bal-rewrite` does at load time what a relaxing linker would:
each `callx` to a leaf procedure becomes `bal` to its second entry plus a no-op.
On the Doom image this rewrites 515 call sites to 186 leaf entries. Calls per frame
fall from 11,478 to 7,148; instructions, loads and stores are unchanged; frames are
identical on both walks ([`results/bal-rewrite.json`](results/bal-rewrite.json)).
The gain depends on what `call` plus `ret` cost against `bal` plus `bx` on this core,
which calibration cases 14 and 15 would measure. [`tools/bal_rewrite.py`](tools/bal_rewrite.py) does the same on the relocatable
image file and gives the same counts and frames.

### 6.3 The register cache is not a bottleneck

The Jx core is described as caching eight register frames (from search results, not
read in the manual). With eight frames the interpreter counts 60 spills per frame on
11,478 calls, at a maximum call depth of 35. Even at 100 cycles per spill and fill
this is about 0.1 ms per frame.

### 6.4 On-chip data RAM for hot globals

The Jx core has 1 KB of on-chip data RAM at addresses `0x000–0x3ff`. It is not part of
the data cache and cannot be evicted. Addresses below 4,096 can also be reached with
the short absolute addressing form, which makes each access a one-word instruction.

Simulation ([`results/onchip-ram-simulation.json`](results/onchip-ram-simulation.json)):
the scalar globals with the most misses per byte were modelled as never missing.

| Bytes moved | Symbols | Read misses per frame | Loads to them | Stores to them |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 46,495 | — | — |
| 256 | 44 | 41,111 | 47,638 | 15,792 |
| 508 | 84 | 40,632 | 50,893 | 16,539 |
| 648 | 94 | 40,596 | 51,471 | 16,559 |

- 44 scalars are the target of 28% of all loads and 17% of all stores in a frame.
- 256 bytes capture almost all of the benefit.
- The model credits only the avoided misses (about 1.5 ms). If on-chip RAM access is
  also faster than a cache hit, and if stores to it avoid the bus, the gain is larger.
  Neither is known for this card.

Who owns that RAM today: a static scan of the stock firmware
([`results/onchip-ram-store-map.json`](results/onchip-ram-store-map.json)) finds 2,077
instructions in the runtime that address `0x000–0x3ff` absolutely. Stock really uses
it: for example `0x30` is an interrupt-disable nesting counter (`ld 0x30`, `cmpdeco`,
`st 0x30`, `inten`), with 218 store sites. 79 of the 256 words have at least one store
site. The longest ranges with no store site are `0x234–0x2fb` (200 bytes),
`0x324–0x3af` (140 bytes) and `0x190–0x20f` (128 bytes).

Limits of that scan: it cannot see access through pointers, and a raw scan also decodes
data as instructions. A read-only snapshot of `0x000–0x3ff` on the card, taken twice,
is needed before any word there is used. The core itself uses the lowest words for
cached interrupt vectors.

The same effect can be had without that RAM by copying hot globals into locals around
the hot loops, which the span and column kernels already do.

### 6.5 Instruction cache and link order

The engine was relinked with the same objects in four other orders
([`results/link-order-and-cache-size.json`](results/link-order-and-cache-size.json)).
Instructions, loads and stores are unchanged and frames stay identical.

| Object order | I-misses per frame | D-misses per frame |
| --- | ---: | ---: |
| Current (source list order) | 6,562 | 46,495 |
| Hot objects first | 2,343 | 52,702 |
| Hot objects last | 2,199 | 53,244 |
| Reverse alphabetical | 2,541 | 46,902 |
| Alphabetical | 2,839 | 46,925 |

- The current order has about three times the instruction-cache misses of the others.
  Most of the excess is in the masked phase (3,824 of its misses).
- Link order also moves global data, which changes data-cache conflicts by up to 14%.
- `-ffunction-sections` is not supported for this target, so ordering is per object
  file.
- The cost of one instruction-cache miss on this card is not known. At 50 to 140
  cycles, 4,000 fewer misses is 2 to 6 ms per frame.

With the older card's cache sizes (4 KB two-way instruction cache, 2 KB data cache) the
same image has 24,939 I-misses and 60,642 D-misses per frame.

### 6.6 Fewer stores in low-detail columns

In low detail each wall sample is written to two adjacent bytes with two `stob`
instructions. [`tools/column-pair-and-regargs.patch`](tools/column-pair-and-regargs.patch) adds a
path to `columns/column.c` that writes one aligned 16-bit value when the two
destinations are adjacent and even, and keeps the byte path otherwise.

- Stores per frame: 94,209 → 80,368 (−14.7%).
- Frames: 168 of 168 identical.
- Model: 0.8 to 2.2 ms per frame. The model underestimates wall time, so the real gain
  may be larger.
- The span kernel already packs two samples into one word store.

### 6.7 Wall loop with globals kept in locals

`R_RenderSegLoop` reads and writes about 30 globals in every column, and the compiler
must reload them after each store because of `-fno-strict-aliasing`.
[`tools/segloop_locals.py`](tools/segloop_locals.py) rewrites the function so the six
loop-carried values and 24 loop-invariant values live in locals, with the carried
values written back when the loop ends. The loop body is otherwise unchanged.

| Per frame | Baseline | With locals |
| --- | ---: | ---: |
| `R_RenderSegLoop` instructions | 55,152 | 49,679 |
| `R_RenderSegLoop` loads | 23,012 | 15,885 |
| `R_RenderSegLoop` stores | 7,549 | 6,476 |
| `R_RenderSegLoop` read misses | 2,254 | 2,931 |
| Whole-frame loads | 170,844 | 163,717 |

- Frames: identical on both walks.
- Loads in the function fall by 31%, but misses rise because spilled locals live on
  the stack and are evicted like any other data.
- Model: about 0.4 ms per frame. Source: [`results/segloop-locals.json`](results/segloop-locals.json).
- Not valid together with patches that read `rw_*` inside the loop (for example the wall
  profile).

**Column arguments in registers.** `R_DrawColumn` and `R_DrawColumnLow` build an
eight-word job structure on the stack for every column, and `doom_column_c` reads it
back: 16 memory operations per column. The i960 passes up to 12 argument words in
registers, so [`tools/column-pair-and-regargs.patch`](tools/column-pair-and-regargs.patch)
adds `doom_column_reg()` with eight scalar arguments. Per frame this removes 4,491
loads and 4,491 stores and 9,000 instructions (v18), with identical frames on both
walks. Model: 0.8–1.2 ms.

### 6.8 Profile-guided optimization with GCC 3.3.6

GCC 3.3.6 supports `-fprofile-arcs` and `-fbranch-probabilities` for i960. Its runtime
normally writes the profile with `fopen` at exit, which the card image cannot do.
Instead:

1. Build with `-fprofile-arcs` and a stub `__bb_init_func`.
2. Run in the interpreter. At the end `doomrun.py --dump-da` finds every object's
   `struct bb` (symbol `LPBX0`), reads the counters from guest memory and writes the
   `.da` files in GCC 3.3's format.
3. Rebuild in the same directory with `-fbranch-probabilities`.

GCC accepted all 77 profile files without a mismatch warning (9,561 arcs, 34.4 million
counted transitions). Source: [`results/pgo-results.json`](results/pgo-results.json).

| Build | Frames identical | Instructions | Taken branches | Not taken | Calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current flags | 168 | 848,277 | 76,589 | 40,232 | 11,478 |
| Current flags + PGO | 168 | 849,809 | 68,871 | 47,788 | 12,634 |
| Flags-only best (v15) | 168 | 787,632 | 63,208 | 43,926 | 11,549 |
| Flags-only best + PGO | 168 | 787,823 | 44,832 | 61,137 | 12,633 |

- PGO reorders blocks so that fewer branches are taken (−10% and −29%). It does not
  reduce instructions, loads or stores.
- Calls rise by about 1,100 per frame. The cause was not investigated; a lost tail call
  is one possibility.
- The benefit depends on what a taken branch costs on this core, which is unknown.
  At one extra cycle it is under 0.2 ms per frame.
- The profile here comes from the same walk it is measured on.

### 6.9 Start-up profile

With 4 KiB WAD reads, as the card bridge uses, the engine executes 74.1 million
instructions before the first frame and issues 5,045 WAD reads for 15.0 MB
([`results/startup-profile.json`](results/startup-profile.json)). The repository
records the same 5,045 reads for the card's baseline run.

| Function | Share of modelled time | Instructions | Note |
| --- | ---: | ---: | --- |
| WAD `cache_copy` | 55% | 45.0 M | 7.4 M word copies at six instructions per word. |
| `R_InitTextureMapping` | 12% | 4.2 M | Called twice; 875,000 read misses. |
| `R_GenerateLookup` | 7% | 4.0 M | 963 calls. |
| `strncasecmp` | 6% | 4.6 M | 137,226 calls from name lookups. |
| `memset` | 2% | 2.8 M | Byte loop. |

The model gives 3.1–4.1 s of processor time for start-up, not counting the host's
service time per read. The word copy is the obvious target: an unrolled loop, or the
four-word `ldq`/`stq` instructions if calibration cases 20–23 show the bus bursts them.
With 64 KiB read-ahead the same start-up copies 57.5 MB and takes 140.7 million
instructions.

### 6.10 Reliability of the recommended flags and remaining test failures

Source: [`../gcc-i960-cc-clobber/results/torture-leaf-fix-and-flags.json`](../gcc-i960-cc-clobber/results/torture-leaf-fix-and-flags.json).
All with the compiler carrying the three patches, in the interpreter.

| Flags | Pass (of 694) | New failures against `-O2` |
| --- | ---: | --- |
| `-O2 -funroll-loops` | 629 | none |
| `-O3 -funroll-loops` | 632 | none |
| `-O2 -mno-leaf-procedures` | 629 | none |
| `-Os -mno-leaf-procedures` | 629 | none |
| `-O2 -mno-tail-call -mno-leaf-procedures` | 629 | none |
| `-O2 -fno-strict-aliasing -funroll-loops -mno-leaf-procedures` | 629 | none |

Adding newlib's headers to the test harness raises the count to 646 at `-Os` and `-O2`.
The 48 that still do not pass:

| Count | Reason |
| ---: | --- |
| 20 | Link: the harness has no `sprintf`, `atexit`, `ffs` or 80-bit float helpers. |
| 10 | Abort: use `long double`, which is 80-bit and unsupported in this soft-float build. |
| 8 | Step limit: long string and memory tests in a slow interpreter. |
| 2 | Compile: one x86-style inline assembly test, one harness header gap. |
| 2 | Trap: `fault` instructions and `__builtin_setjmp`, which the interpreter does not model. |
| 6 | Abort, not i960-specific as far as examined: `bitfld-1`, `builtin-constant`, `20020412-1` (variable-size `va_arg`), `920428-2`, `eeprof-1`, `complex-6`. |

One of these is worth knowing about. `bitfld-1` fails at every optimization level
because GCC 3.3 drops a cast of an unsigned bit-field to `unsigned`: with
`unsigned u:7`, the expression `i % (unsigned) bit.u` is evaluated as signed. A modern
host compiler evaluates it as unsigned, so such code would behave differently on the
card and on the host. No use of this pattern was looked for in Doom.

No further i960-specific miscompile was found beyond the three described here and in
the compiler document.

### 6.11 More store and call reductions

Seven further prototypes, each with identical frames on the walks
([`results/store-and-call-reduction.json`](results/store-and-call-reduction.json)):

**Span alignment** ([`tools/span-align.patch`](tools/span-align.patch)). In low detail a
span's destination is even but only word-aligned half the time. The existing kernel
then writes four separate bytes for every two samples. Emitting one sample as a 16-bit
store first makes every following pair use the aligned word store. `doom_span` stores
fall from 15,458 to 7,894 per frame; byte and 16-bit stores in the whole frame fall
from 56,061 to 46,055.

**`FixedMul` inline** (`DOOM_INLINE_FIXEDMUL=1` with the overrides patch). `FixedMul`
is called 3,794 times per frame, a third of all calls. As an `always_inline` function
with the same expression it removes those calls and 32,000 instructions per frame
(3.8%).

**Word-aligned visplane arrays** (`DOOM_VISPLANE_ALIGN=1`). `R_FindPlane` and
`R_CheckPlane` clear a 320-byte array about 30 times per frame. The array starts at an
odd offset in `visplane_t`, and newlib's word `memset` only handles aligned
destinations, so even with `--fast-memory` these are 9,000 byte stores per frame.
Three padding bytes in front of the array make them word stores: `memset` falls from
36,729 to 6,787 instructions and from 9,146 to 2,442 stores per frame.

**Status-bar numbers only when changed** (`DOOM_STNUM_SKIP=1`). Outside the renderer,
the frame spends about 6.3 ms by the model
([`results/phase-functions-and-callers.json`](results/phase-functions-and-callers.json)):
screen copy 3.5 ms, then `memcpy` 0.7 ms and `V_DrawPatch` 0.5 ms. Both of the latter
come from the status bar: every number widget is erased with `V_CopyRect` (97 small
copies per frame) and redrawn (21 patches) whether or not its value changed.
Redrawing only on a change, a refresh request, or after the widget was off removes
36,000 instructions, 5,700 loads and 3,600 stores per frame. It relies on the
persistent `I_VideoBuffer` the project already keeps.

**Wall and span parameters as arguments** (`DOOM_DIRECT_ARGS=1`,
[`tools/direct_args.py`](tools/direct_args.py)). `R_RenderSegLoop` and `R_MapPlane` hand
each column and span to the drawing function through seven or eight global variables,
which the drawing function reads back. For the low-detail wall and span paths the
prototype calls direct-argument versions instead; every other column and span function
keeps the global protocol. This removes 6,700 loads, 7,100 stores and 1,600 read
misses per frame.

**Dedicated low-detail span loop** (`-DDOOM_SPAN_LOWLOOP`, in
[`tools/span-align.patch`](tools/span-align.patch)). The compiled span loop tests the
detail mode and the destination alignment for every pixel pair and packs the two
pixels with six instructions. A separate loop for the aligned low-detail case drops
both tests and packs with four. `doom_span` falls from about 194,000 to 157,000
instructions per frame. It passes `render/test_span.c` under sanitizers.

**Everything together** (v37): the compiler with all three fixes, unrolling, `-O2`
everywhere, fast memory, paired column stores, span alignment and the low-detail span
loop, aligned visplanes, register-passed column arguments, wall-loop locals, direct
wall and span arguments, inline `FixedMul`, the status-bar change, and the `bal`
rewrite applied by [`tools/bal_rewrite.py`](tools/bal_rewrite.py) to the relocatable
image.

| Per frame (walk) | Baseline (v1) | Everything (v37) | Change |
| --- | ---: | ---: | ---: |
| Instructions | 848,277 | 656,723 | −23% |
| Loads | 170,844 | 141,806 | −17% |
| Stores | 94,209 | 48,455 | −49% |
| Byte and 16-bit stores | 56,061 | 18,520 | −67% |
| Calls | 11,478 | 6,368 | −45% |
| Taken branches | 76,589 | 46,133 | −40% |
| Read misses | 46,495 | 44,642 | −4% |
| Model, walk | 40.1–49.5 ms | 32.4–37.3 ms | −19% to −25% |
| Model, static start view | 50.3–62.2 ms | 40.7–46.6 ms | −19% to −25% |

- Frames are identical to host-native on all three walks (168, 400 and 2,000 frames).
- The host-native engine built with the same source prototypes also renders the same
  2,000 frames as the unmodified host-native engine, so the changes are equivalent in
  C and not only as compiled for the i960.
- The span and column prototypes also pass the project's `render/test_span.c` and a new
  randomized comparison of 400,000 column jobs
  ([`tools/column_prototype_test.c`](tools/column_prototype_test.c)), both under
  address and undefined-behaviour sanitizers on the host.
- The model does not credit the removed calls or taken branches and treats all stores
  alike, so the real effect could be larger (see the next section).
- `bal_rewrite.py` removes the relocation entries of the rewritten displacement words.
  The project's `runtime/platform/pack_engine.py` accepts the rewritten object
  unchanged: 13,013 relocations instead of 13,408, with its three-address cross-check
  passing. The unrewritten prototype image packs as well.
- The project's `runtime/engine/admit.py --play` also completes on the rewritten image
  and writes `engine_identity.h`, the manifest, the template and the relocation table
  (memory 837,984 bytes, admission storage 890,036 bytes). This is offline packaging
  only; the manifest says `executed_on_card: false`.
- The prototypes work with optional flat planes. A `--runtime-flat` build with every
  prototype gives the same 168 frames as the baseline `--runtime-flat` build on a walk
  that toggles F6 twice. Per frame it runs 562,416 instructions, 124,304 loads and
  48,025 stores instead of 725,643, 150,850 and 86,479; the model gives 28.7–33.5 ms
  instead of 35.2–43.9 ms ([`results/flat-and-admission.json`](results/flat-and-admission.json)).

### 6.12 Do narrow stores cost more? An ECC question

Two observations point the same way:

- For the static view the model matches planes and masked drawing with a store cost
  of 7 cycles but needs about 13 for walls (section 4.2). Wall stores are 71% byte
  stores; plane stores are 61% byte stores only because of the alignment issue above.
- The boot block writes `14` to the memory controller's ECC control register (`0x1534`)
  on the path taken for one memory-module type, and the runtime reads the ECC error
  log registers (`0x153c`, `0x1544`). A search result quoting the RM/RN evaluation-board
  manual lists a single-byte write with ECC as an 11-clock read-modify-write. The
  manual itself was not opened.

If ECC is enabled on this card, every store narrower than the memory data path would
be a read-modify-write. Solving for a separate byte-store cost from the two wall rows
gives about 18 cycles against 7 for word stores, but that two-cost model then
overestimates planes by 1.6 ms, so the data do not settle it
([`results/model-validation-bytestore.json`](results/model-validation-bytestore.json)).

What would settle it, all read-only or bounded:

- Read `0x1534` once on the card.
- Calibration cases 22–25: word, four-word, two-word and byte stores over the same
  64 KiB.

If narrow stores are expensive, the paired column store, span alignment and word
`memset` matter more than the model says, and two-word (`stl`) span and fill stores
become worth trying.

**Later, from the manual** ([MEMORY-SYSTEM-STUDY.md](MEMORY-SYSTEM-STUDY.md)): the RM/RN
manual was opened. With ECC on, a write narrower than the SDRAM data bus is a
read-modify-write (273158, section 13.3.7.2). The boot block turns ECC on
unconditionally for board selector 11, the value the repository records for this card.
The bank size and part type it programs imply a 32-bit data bus, so byte and 16-bit
stores would be read-modify-writes and word stores would not. The card read and the
calibration cases above are still what confirms it.

### 6.13 Facts about the i960 backend options

Read from `gcc-3.3.6/gcc/config/i960/i960.h` and `i960.c`:

- `-mrp`, `-mja`, `-mjd`, `-mka` and `-msa` all set the same two flags: K-series and
  complex addressing. There is no Jx-specific tuning.
- `-mjf` additionally sets hardware floating point, which is wrong for a JF core.
- Leaf procedures and tail calls are switched on at optimization level 2 and above,
  and `-Os` counts as level 2. The source comments that tail-call validity detection
  "is not totally complete".
- Code alignment and branch-prediction suffixes are only set by `-mca`/`-mcf`. The
  branch-prediction flag is marked "not used currently".
- The scheduling description models two ALUs with a 2-cycle load, a 5-cycle multiply
  and a 35-cycle divide for every processor. It is not a Jx model.
- `-fprofile-arcs` compiles and references `__bb_init_func`. Section 6.8 shows a way to
  collect its profile without target file I/O.

### 6.14 Multi-word loads: card evidence and two prototypes

The card has already timed two screen copies that differ only in access width
(`artifacts/current/wide-screen-copy-20261018`). Both copy 64,000 bytes between two
buffers far larger than the data cache:

| Copy | Loop body | Card time | Cycles per load and store pair |
| --- | --- | ---: | ---: |
| `copy.h` | 4 × (`ld`, `st`) + 4 instructions, 4,000 times | 6.5 ms | 39.4 for 4 bytes |
| `wide.h` | 4 × (`ldl`, `stl`) + 4 instructions, 2,000 times | 3.0 ms | 36.3 for 8 bytes |

- **A two-word load and store costs about the same as a one-word load and store.** The
  card figures are averages on a 10 ms clock; with ±0.25 ms the ranges are 37.8–40.9
  and 33.1–39.4 cycles. So the second word of a bus access costs at most a few cycles.
- This is a second, independent check of the model. It predicts 3.5–4.3 ms for
  `wide.h` (card 3.0) and 6.9–8.5 ms for `copy.h` (card 6.5). Both favour the low store
  cost (7 cycles or less).
- The `cache_bench` word copy (case 5) costs 52 cycles per pair, 13 more than `copy.h`.
  The two differ in addressing mode (scaled index against register plus offset) and
  in loop overhead per pair. Calibration cases 2–5 and 30 would separate these.

**Four-word screen copy** (`-DDOOM_SCREEN_QUAD`, in
[`tools/all-prototypes.patch`](tools/all-prototypes.patch)). An assembly loop with
`ldq`/`stq`, used when both buffers are 16-byte aligned, otherwise the existing code
runs. GCC never emits these instructions. All frames are unchanged. The copy falls
from 8,000 to 4,000 bus accesses each way; if a four-word access also costs about the
same as a one-word access, the copy takes about 1.5–1.8 ms instead of 3.0 ms. With
everything else in v37 the model gives 30.7–35.1 ms per frame (v37: 32.4–37.3). Whether
the card's two buffers are 16-byte aligned was not checked.

**Column source prefetch** (`-DDOOM_COLUMN_PREFETCH`). Before drawing a column that
spans at least eight source bytes, read those bytes with `ldq`. A byte load validates
one word of a cache line; if `ldq` validates all four, one bus access replaces up to
four misses. All frames are unchanged. The result depends on whether `ldq` validates
all four words:

| Assumption | Column read misses per frame | Model, whole frame |
| --- | ---: | ---: |
| No prefetch (v37 + quad copy) | 6,059 | 30.7–35.1 ms |
| Prefetch, `ldq` validates four words | 2,763 | 29.9–34.4 ms |
| Prefetch, `ldq` validates one word | 6,438 | 31.1–35.5 ms |

So it gains about 0.7 ms or loses about 0.4 ms. The Jx manual says every word read by
`ldl`, `ldt` or `ldq` is updated in the cache (272483-002, section 4.5.2), so the gain
is the expected case; calibration cases 26–28 (section 9) would confirm it on the card. If every miss filled a whole line the frame would have 25,023 misses
instead of 46,495 (section 8), so `ldq` prefetch of other sequentially read data is the
only known lever on read misses; the column case is the easiest and is small.

Start-up could use the same instructions: `doom_nl_cache_copy`, the WAD cache word
copy, runs 45 of the 74 million start-up instructions at six per word (section 6.9).

Source: [`results/multiword.json`](results/multiword.json). The interpreter option
`--multi-valid` selects the four-word assumption.

### 6.15 Assembly rewrite study, and a stack-load problem in the wall-loop prototype

Full text: [ASM-REWRITE-STUDY.md](ASM-REWRITE-STUDY.md).

- The span and column pixel loops compiled from the prototype C are already at the
  hand-written instruction minimum (10.25 and 8.75 instructions per sample). Assembly
  gains nothing there.
- Assembly is worth about 1.0 ms in the wall loop and 1.3 ms in the plane-span chain
  (modelled), by keeping per-column and per-span values in registers across calls.
- `DOOM_SEGLOOP_LOCALS` (section 6.7) doubles stack loads to 10,316 per frame. The task
  stack is uncached on the card, so that is about 2.8 ms. `DOOM_SEGLOOP_KEEP=` reads the
  invariants from globals instead: 279 stack loads, frames identical on all three walks.
  Use it, or the arena-stack kernel experiment, whenever `DOOM_SEGLOOP_LOCALS` is on.

- Steps 1–3 of that study are now built as options (`DOOM_SEGLOOP_KEEP=`,
  `DOOM_TABLE_LAYOUT=1`, `DOOM_SEGLOOP_SPLIT=split`): build v43, model 29.4–33.6 ms
  against 33.4–37.9 ms for v40 with an uncached stack. Frames identical on all walks,
  host build, high detail, flat planes; packing and admission pass.

## 7. Applying the handbook ideas to this card

The January 1995 handbook *i960 Processors and Related Products* (order 272084) is
listed on bitsavers. It could not be opened from the sandbox; the notes below apply
its ideas using what was measured here.

| Handbook topic | What the offline work says for the 80960RS |
| --- | --- |
| Logical memory templates and cache control | Already used by the project's private cache map. The model confirms the map is essential: an uncached load is about 35 cycles. |
| Register-frame cache | Not a bottleneck: 60 spills per frame (section 6.3). No work needed. |
| Timers and interrupt handling | Not examined in this cycle. |
| Profile-guided optimization | Done with GCC's own two-pass mechanism (section 6.8): fewer taken branches, no fewer instructions, small modelled gain. The profile is also available directly, with exact counts per function and instruction address. |
| Hot-path layout | Worth doing: link order alone changes I-misses threefold (section 6.5). 90% of execution is in 9.9 KB of code, which fits the 16 KB cache if kept together. |
| Instruction scheduling | The backend has no Jx scheduling model (section 6.13), and frame time is memory-bound, so little is expected. |
| Frequently used data in faster memory | The largest modelled gain: 44 scalars take 28% of loads and 17% of stores (section 6.4). Needs an ownership check of the on-chip RAM first. |
| MON960 as a debug-monitor model | Not examined. The offline interpreter now covers much of what a monitor would be used for when studying engine behaviour. |

The handbook's JA/JF cache sizes do not apply. The sizes modelled here (16 KB
instruction cache, 4 KB data cache) come from the card's `dcctl` status for the data
cache and from search results for the instruction cache.

## 8. Limits

- **The model has no cost for SDRAM row changes or for the bus interface.**
  [MEMORY-SYSTEM-STUDY.md](MEMORY-SYSTEM-STUDY.md) reads the manuals: the memory
  controller keeps one 1 KiB row open per 4 MiB leaf, and about 40% of a frame's bus
  accesses change row (58,000 per frame under the reconstructed card layout). The manual
  gives 6 SDRAM clocks per change. The fitted costs absorb an average of this.

- **No hardware.** Every time in milliseconds is a model output.
- **The cost model has four numbers fitted to seven loops.** It does not separate
  addressing modes, branch direction, byte from word stores, sequential from strided
  stores, or call cost. It ignores instruction-cache misses entirely because their cost
  is unknown. It matches seven card phase timings it was not fitted to (section 4.2).
- **The per-word data-cache behaviour is inferred** from two timings, not read in a
  manual. With 16-byte line fills instead, the model gives 25,023 misses per frame and
  34.3–43.7 ms. Letting stores validate cached words changes misses by about 1%
  ([`results/cache-model-sensitivity.json`](results/cache-model-sensitivity.json)).
- **Most runs used Ubuntu's WAD build.** The main runs were repeated with the pinned
  file and are identical in frames and per-frame counts (section 3.4); the others were not
  repeated.
- **Three workloads, one level.** A 160-frame walk for the counts, and a 400-frame walk
  with firing and a 2,000-frame random play-through for frame equality, all in E1M1. Identical frames across variants do not prove
  the variants are correct elsewhere.
- **The interpreter keeps register frames in a host list**, so `longjmp` across frames
  would fail. The run stops before the engine exits, so this path is not exercised.
- **Search-only facts:** the eight-frame register cache, the 16 KB two-way instruction
  cache, and the existence and location of the handbook.

## 9. Proposed card measurements

[`tools/calib2.h`](tools/calib2.h) is a second kernel set in the style of
`cache_bench/bench.h`: 34 cases, written in assembly so the addressing mode is fixed.
Each case differs from its baseline by one operation.

It is packaged to run on the card with little work, but **has not run on a card**:

- [`tools/all-prototypes.patch`](tools/all-prototypes.patch) adds
  `runtime/cache_bench/calib2.h` and `record2.h` and a two-line hook in
  `runtime/platform/port.c`. Building the platform with `PLAT_DEFS=-DDOOM_CALIB2` runs
  one case per frame, cycling through all 34, and writes a record (`C2B1`) in the
  512-byte frame trailer at offset 65024, like the existing benchmark. Add
  `-DC2_STEPS=4194304u` for a card with a 10 ms clock, and `-DC2_READ_ECC_CONTROL` to
  also record five configuration registers, read only: ECC control `0x1534`, SDRAM
  control `0x1504`, the two boundaries `0x150c` and `0x1510`, and the bus-interface
  control `0x1640`. The manual lists none of them as read-clear.
- It was tested end to end in the interpreter inside the real platform image: 36
  frames, every record valid, guards intact, all result words equal to the standalone
  run.
- [`tools/calib2_decode.py`](tools/calib2_decode.py) reads frames or trailers, checks
  the result words against [`results/calib2-counts.json`](results/calib2-counts.json),
  and prints cycles per iteration and the derived cost of each operation. With
  `--predict` it prints what the current model expects, for comparison.
- The recorder allocates 128 KiB from the engine's allocator for the test buffer and
  frees it, checks 16-byte guards on both sides, and makes no cache-control or
  memory-controller writes. It uses the trailer area, so it cannot be combined with
  the other trailer users (wall profile, input trace, cache bench).

| Cases | Question answered |
| --- | --- |
| 0, 1 | Cycles per plain instruction and per loop branch. |
| 2, 3, 4, 5, 6 | Cached load cost by addressing mode: register indirect, offset, scaled index, and the same data with the address computed in registers. Decides `-mno-complex-addr`. |
| 7, 8, 9 | Word, byte and 16-bit store cost. |
| 10, 11, 12 | Stores at a 320-byte stride: one byte, two adjacent bytes, one 16-bit unit. Predicts the column-pair gain. |
| 13 | On-chip data RAM read cost (read-only, words `0x380–0x3fc`). |
| 14, 15 | `call`/`ret` against a register branch and return. Predicts the leaf-procedure gain. |
| 16, 17, 18 | `mulo`, `emul`, `divo`. |
| 19 | Alternating forward branch. |
| 20, 21, 22, 23 | Single-word loads and stores against the four-word `ldq`/`stq` forms over 64 KiB. If the bus bursts them, copies and clears should use them; GCC never emits them. |
| 24, 25 | Two-word (`stl`) and byte stores over the same 64 KiB. With 22 and 23 these show whether narrow stores cost more (section 6.12). |
| 26, 27, 28 | `ldq` followed by loads of the other three words of its line, the same with a one-word first load, and `ldl` followed by its second word. Shows whether multi-word loads validate all their words in the data cache (section 6.14). |
| 29, 30 | A 64 KiB copy with `ldq`/`stq` and with `ld`/`st`, same addressing mode. |
| 31, 32, 33 | SDRAM row changes: two load streams 64 KiB apart, two store streams 64 KiB apart, and loads at a 1,028-byte stride. Gives the cost the model lacks (section 8). |

## 10. Follow-ups, in order

[CARD-SESSION-PLAN.md](CARD-SESSION-PLAN.md) turns this list into five proposed card
sessions with builds, expected results and decision rules.

1. **Card run with the patched compiler**, play build unchanged otherwise. Expect the
   four pixels to disappear. This is also the first card validation of the compiler fix.
2. **Read the ECC control register `0x1534` once** (read-only), and
   **run `calib2.h` once on the card.** One session turns the model's guesses into
   measured costs per operation.
3. **Change the engine link order** and measure on the card. No source or flag change.
4. **Try the paired column store** on the card with the existing full audits.
5. **Snapshot `0x000–0x3ff` read-only**, twice, to see which on-chip words are stable.
   Then decide whether hot globals can go there in exclusive mode.
6. **Add `always_inline` to `R_ColumnIndex`** for builds that do not use
   `--fast-columns`.
7. **Try the wall-loop locals and register-argument changes** on the card after item 2
   shows what loads cost. Use `-mno-leaf-procedures` in any case (section 6.2), or the
   leaf-return fix if a `bal` rewrite tool is written.
8. **Flags**: after item 1, `-funroll-loops` on the hot files, `-O2` for the platform,
   `--fast-memory`, and `-mno-leaf-procedures`. Each is a small gain.
9. Done: the remaining runs were repeated with the pinned WAD (section 3.4).
10. **Run calibration cases 26–33 and record the five configuration registers** with the
    rest of `calib2.h`. They confirm the four-word copy and column prefetch (section 6.14)
    and measure the SDRAM row-change and narrow-store costs
    ([MEMORY-SYSTEM-STUDY.md](MEMORY-SYSTEM-STUDY.md)).
