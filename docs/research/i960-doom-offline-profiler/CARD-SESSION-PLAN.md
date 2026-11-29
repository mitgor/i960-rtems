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
| Decide the kernel compiler | The kernel embeds the engine's identity header, so it is rebuilt for every engine image. The project builder compiles it with the same `--cross`. To change one thing at a time, rebuild the kernel with the accepted compiler (`rtems/accele160/doom_dma/build.sh RTEMS_BUILD ACCEPTED_BIN OUT` after copying `admission/engine_identity.h`). | Only the engine and its private library come from the patched compiler. |
| Build both session images | [`tools/prepare_card_sessions.sh`](tools/prepare_card_sessions.sh) runs the project's own AcceleRAID builder for sessions 1 and 2. | Offline result below. |

### Offline rehearsal of the builds

Done in this sandbox ([`results/card-session-images.json`](results/card-session-images.json)):

- The proposed toolchain recipe ran unmodified from download to install (exit 0, three
  patches applied).
- `game/doom/play/accele160/build.py`, from a clean export, with that compiler: engine,
  platform, packing and admission stages pass for both sessions. The kernel stage cannot
  run here because it needs the accepted RTEMS build directory.
- Session 1 image: 819,920 bytes of memory, 873,948 admission bytes, 13,507 relocations.
  In the interpreter its frames equal host-native on 168/168. The hazard scan finds only
  the two constant tables.
- Session 2 image: 823,328 and 877,568 bytes. In the interpreter all 34 calibration
  records are valid.
- The image embeds its build directory in assertion strings, so its hash and admission
  identity change with the `--work` path. Build on the PC in the final location.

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
- **Run:** at least 68 frames (two passes over 34 cases).
- **Frame deadline:** with the default 1,048,576 iterations the model's longest case
  takes about 1.6 s (cases 26 and 27); most take 0.05–0.9 s. Check the host's per-frame
  deadline first. `-DC2_STEPS=4194304u` gives better resolution on the 10 ms clock but
  makes the longest frame about 6 s.
- **The register reads:** `-DC2_READ_ECC_CONTROL` reads five configuration registers
  once per frame: `0x1534`, `0x1504`, `0x150c`, `0x1510`, `0x1640`. Manual 273158 lists
  them as plain read/write registers, none read-clear
  ([MEMORY-SYSTEM-STUDY.md](MEMORY-SYSTEM-STUDY.md), section 8). It can be left out; the
  rest still works.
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
| Do `ldq`/`ldl` fill the cache line | 26–28 | The Jx manual says yes. Confirms the column prefetch gain (+0.7 ms). |
| SDRAM row change | 31–33 | A cost the model lacks; about 58,000 per frame. Decides whether buffer placement by 4 MiB leaf is worth anything. |
| Registers | — | ECC on or off, 32- or 64-bit data bus, instruction prefetch on or off. If prefetch is off, turning it on is a one-bit experiment for session 5. |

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
| 3a | Add `DOOM_SEGLOOP_KEEP=` to step 3 | Stack loads 10,316 → 279. Without it step 3 puts 15 loads per wall column on the uncached task stack (modelled 2.8 ms). A/B it against step 3 alone, and against step 3 with the arena-stack kernel. See [ASM-REWRITE-STUDY.md](ASM-REWRITE-STUDY.md). |
| 3b | `DOOM_TABLE_LAYOUT=1 DOOM_SEGLOOP_SPLIT=split` (needs 3a) | Read misses −11%, model −1.5 ms. Try `view`, `sincos`, `pcache` one at a time if the combined step does not gain. `sincos` takes 64 KiB of the zone. |
| 4 | Leaf-return patch and `tools/bal_rewrite.py` | Calls −38% alone, −8% after step 3. |
| 5 | `-DDOOM_SCREEN_QUAD` | Screen copy 3.0 → about 1.6 ms. Needs both buffers 16-byte aligned; otherwise it falls back. |
| All | v37 plus step 5 | Model 40.1–49.5 → 30.7–35.1 ms (stack counted as cached). |
| All, with 3a and 3b | v43 | Model with an uncached stack: 41.1–50.6 → 29.4–33.6 ms. |

- The flat-planes option works with all of them (README section 6.11).
- The project's `pack_engine.py` and `admit.py --play` accept the resulting image
  offline. Each option changes the image, so each needs its own admission.
- `wide.h` and other patched files change the build record's source hashes even when
  no option is set. The compiled image is byte-identical in that case.

## Session 5: only after reading the results

- **On-chip data RAM for hot globals.** First take two read-only snapshots of
  `0x000–0x3ff`. Stock firmware uses part of it. This is the largest modelled gain
  (28% of loads) and the one with the most ownership risk.
- **Column prefetch**, after cases 26–28 confirm what the manual says.
- **Instruction prefetch bit** (`0x1640` bit 0), if the register read shows it off.
- **ECC off during exclusive Doom** is the largest and riskiest idea in the memory study.
  Not before everything above is measured, and only on a spare.
