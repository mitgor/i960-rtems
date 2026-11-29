# Proposed card sessions for the offline findings

Date: 2026-11-29. This is a proposal written offline. Nothing in it has run on a card,
and it changes no builder, toolchain or procedure in the repository. Every session
keeps the project's existing rules: exact card identity, full ownership and system
audits, STOP, and paired pre/post stock-flash reads. No session writes flash.

The background and all numbers are in [README.md](README.md). "Model" means the cost
model of its section 4.2. The model's range is for a store cost of 7 to 17 cycles.

## Before any session

| Step | How | Expected |
| --- | --- | --- |
| Build the patched compiler beside the accepted one | [`../gcc-i960-cc-clobber/toolchain-patched.sh.diff`](../gcc-i960-cc-clobber/toolchain-patched.sh.diff). The accepted toolchain stays untouched. | A second prefix. |
| Check the 64-bit literal fix | Compile [`../gcc-i960-cc-clobber/tools/host64_constants.c`](../gcc-i960-cc-clobber/tools/host64_constants.c) with both compilers. | Stock shows the truncated constant, patched does not. |
| Check the condition-code fix | Run [`../gcc-i960-cc-clobber/tools/cc_hazard_scan.py`](../gcc-i960-cc-clobber/tools/cc_hazard_scan.py) on the new engine object. | No hit in `R_PointOnSide`, `R_PointOnSegSide`, `P_PointOnLineSide`, `P_PointOnDivlineSide`, `P_DivlineSide`. |
| Keep the kernel | Use the accepted RTEMS kernel binary. Only the Doom engine and its private library are rebuilt. | Kernel hash unchanged. |

## Session 1: the compiler fix (correctness)

- **Build:** the current AcceleRAID play build with the patched compiler. No other
  change. Keep `--point-side-o0`.
- **Run:** the existing 32-frame gate with the native comparison.
- **Expected:** the four native/card pixel differences at (140–141, 91–92) disappear.
  All frames equal the host-native build. Frame rate within 1% (instructions −0.3%).
- **If the four pixels remain:** the offline reproduction does not describe the card.
  Stop and compare the card's `r_main.o` code for `R_PointOnSegSide` with the offline
  object before trying anything else.
- **Why first:** it validates the compiler on hardware. Every later session uses it.

## Session 2: calibration (measurement only)

- **Build:** session 1's build with
  `PLAT_DEFS="-DDOOM_CALIB2 -DC2_READ_ECC_CONTROL"` from
  [`tools/all-prototypes.patch`](tools/all-prototypes.patch). It runs one fixed loop
  per frame and writes a `C2B1` record in the frame trailer.
- **Run:** at least 62 frames (two passes over 31 cases).
- **Frame deadline:** with the default 1,048,576 iterations the model's longest case
  takes about 1.6 s (cases 26 and 27); most take 0.05–0.5 s. Check the host's per-frame
  deadline first. `-DC2_STEPS=4194304u` gives better resolution on the 10 ms clock but
  makes the longest frame about 6 s.
- **The ECC read:** `-DC2_READ_ECC_CONTROL` reads local address `0x1534` once per
  frame. Check in manual 273158 that a read has no side effect before enabling it. It
  can be left out; the rest still works.
- **Decode:** `tools/calib2_decode.py results/calib2-counts.json FRAMES...`. It checks
  each result word and prints cycles per operation. `--predict` prints the model's
  expectation.

What each answer decides:

| Measurement | Cases | Decision |
| --- | --- | --- |
| Cached load by addressing mode | 2–5 | If scaled-index loads cost more, try `-mno-complex-addr` on hot files only (as a whole it adds 22% instructions). |
| Byte and 16-bit stores against word stores | 7–9, 22–25, and `0x1534` | If narrow stores cost more (ECC read-modify-write), the paired column store and span alignment are worth more than the model says. |
| Stores at a 320-byte stride | 10–12 | Direct prediction of the paired column store. |
| On-chip RAM load | 13 | Whether moving hot globals there is worth the ownership work. |
| `call`/`ret` against `bal`/`bx` | 14, 15 | Value of the leaf-return patch and `bal` rewrite. The model gives them nothing. |
| Four-word loads and stores | 20–23, 29, 30 | Value of the `ldq`/`stq` screen copy. |
| Do `ldq`/`ldl` fill the cache line | 26–28 | Whether the column prefetch is a gain (+0.7 ms) or a loss (−0.4 ms). |

## Session 3: changes that need no new source

One A/B/B/A run each, existing method. Frames must stay identical in all of them.

| Change | How | Model |
| --- | --- | --- |
| Link order | Reorder the engine objects (README section 6.5). | Instruction-cache misses 6,600 → about 2,300 per frame with hot objects first. The model has no cost for them; this run measures it. |
| Flags | `-O2 -funroll-loops` on the hot files, `-O2` elsewhere, `--fast-memory`. | 40.1–49.5 → 39.2–48.5 ms. |
| `-mno-leaf-procedures` | Add to the flags above. | Removes three instructions per leaf call. |

## Session 4: source prototypes

All are in `tools/all-prototypes.patch`, off unless their option is set. All give
frames identical to host-native offline on walks of 168, 400 and 2,000 frames. Suggested
order, most certain first:

| Step | Options | Counts per frame, each measured alone against the baseline |
| --- | --- | --- |
| 1 | `-DDOOM_COLUMN_PAIR -DDOOM_SPAN_ALIGN -DDOOM_SPAN_LOWLOOP` | Stores −15% and −8%; the low-detail span loop removes 4% of instructions. |
| 2 | `DOOM_VISPLANE_ALIGN=1 DOOM_STNUM_SKIP=1` | Stores −8% and −4%, instructions −5% and −4%. |
| 3 | `DOOM_COLUMN_REGARGS=1 DOOM_DIRECT_ARGS=1 DOOM_SEGLOOP_LOCALS=1 DOOM_INLINE_FIXEDMUL=1` | Loads about −10% together, stores about −12%, calls −33% (inline `FixedMul`). |
| 4 | Leaf-return patch and `tools/bal_rewrite.py` | Calls −38% alone, −8% after step 3. |
| 5 | `-DDOOM_SCREEN_QUAD` | Screen copy 3.0 → about 1.6 ms. Needs both buffers 16-byte aligned; otherwise it falls back. |
| All | v37 plus step 5 | Model 40.1–49.5 → 30.7–35.1 ms. |

- The flat-planes option works with all of them (README section 6.11).
- The project's `pack_engine.py` and `admit.py --play` accept the resulting image
  offline. Each option changes the image, so each needs its own admission.
- `wide.h` and other patched files change the build record's source hashes even when
  no option is set. The compiled image is byte-identical in that case.

## Session 5: only after reading the results

- **On-chip data RAM for hot globals.** First take two read-only snapshots of
  `0x000–0x3ff`. Stock firmware uses part of it. This is the largest modelled gain
  (28% of loads) and the one with the most ownership risk.
- **Column prefetch**, only if cases 26–28 show cached loads after `ldq`.
