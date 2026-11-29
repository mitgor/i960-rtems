# Which parts of Doom are worth rewriting in assembly

Date: 2026-11-29. Offline only: interpreter counts and the cost model of
[README.md](README.md) section 4.2. **Nothing here has run on a card.**
Data: [`results/asm-rewrite-study.json`](results/asm-rewrite-study.json) (per-instruction
counts for twelve hot functions, four build variants).

## Short answer

- **The two pixel loops are already at the hand-written minimum.** GCC's output for the
  span and column loops in the best C build (v40) has no instruction I could remove by
  hand without changing the data layout. Rewriting them in assembly gains about nothing.
  This matches the repository's own card test of 2026-10-15, where the assembly column
  kernel was no faster than specialised C.
- **Assembly pays in the code around the loops**, where the compiler runs out of
  registers and reloads the same values for every column or span. Ranked by modelled gain:
  1. the wall-column loop `R_RenderSegLoop`, about 1.0 ms per frame;
  2. the plane-span chain `R_MakeSpans` → `R_MapPlane` → `R_PlaneSpanLow` → span set-up,
     about 1.3 ms per frame;
  3. the masked-column path, about 0.2 ms.
- Together that is about 2.5 ms of a modelled 31–35 ms frame, or 8%. Roughly half of it
  can also be had in C.
- **A larger gain turned up on the way and needs no assembly.** The wall-loop prototype
  (`DOOM_SEGLOOP_LOCALS`) makes GCC keep 15 values per column on the stack, and the task
  stack is not data-cached on the card. A new option, `DOOM_SEGLOOP_KEEP=`, reads those
  values from their globals instead. Stack loads fall from 10,316 to 279 per frame and
  frames are unchanged. Modelled gain on the card as it runs today: about 2.4 ms per frame.

## 1. Method

- Build: v40 of README section 6.14 (all source prototypes, `-O2 -funroll-loops` on hot
  files, `bal` rewrite, `ldq`/`stq` screen copy), patched compiler, pinned WAD.
- Run: the 168-frame walk with `--jx --insn-profile FUNCTIONS`, which records how often
  each instruction ran and how many of its loads missed the data cache.
  `tools/insn_profile_show.py RESULT.json FUNCTION...` prints the hot instructions.
- Cost model: 1 cycle per plain instruction, 2 per branch, 8 per cached load, 35 per
  missed load, 7–17 per store, at 10 ns per cycle. The 8-cycle cached load is a fitted
  value, not a measured one. Calibration cases 2–5 of `tools/calib2.h` measure it. If a
  cached load is cheaper on the card, every "loads removed" estimate below shrinks in
  proportion.

## 2. Where v40 spends its time

Per frame, grouped by the code a rewrite would cover. Milliseconds are the model's low
store cost.

| Group | Functions | Instructions | Loads | Read misses | ms |
| --- | --- | ---: | ---: | ---: | ---: |
| Span loop | `doom_span` | 164,624 | 29,447 | 9,177 | 6.8 |
| Column loop | `doom_column_reg` | 135,995 | 27,682 | 6,011 | 5.9 |
| Wall chain | `R_RenderSegLoop`, `R_StoreWallRange`, `R_WallColumnLow`, `R_GetColumn` | 92,071 | 27,777 | 4,477 | 4.7 |
| Plane chain | `R_MakeSpans`, `R_MapPlane`, `R_PlaneSpanLow`, `R_DrawPlanes` | 98,873 | 17,209 | 6,193 | 4.2 |
| Masked | `R_DrawMaskedColumn`, `R_DrawSprite` and helpers | 34,634 | 10,634 | 2,300 | 2.0 |
| Screen copy | `doom_screen_copy` (already assembly) | 16,005 | 4,000 | 4,000 | 1.8 |
| Everything else | game logic, BSP walk, status bar | about 106,000 | about 21,000 | about 8,100 | about 5.4 |
| **Frame** | | 648,720 | 137,806 | 40,288 | 30.7–35.1 |

Of the frame's modelled time, about 46% is missed loads, 25% cached loads, 20% plain
instructions and 10–20% stores. Assembly can remove instructions and cached loads. It
cannot remove a missed texture load.

## 3. The pixel loops: nothing left for assembly

### 3.1 Span loop (low detail, word aligned)

One pass writes two words, which is four texture samples and eight pixels. It runs 3,413
times per frame and uses 41 instructions:

| Work | Instructions per sample |
| --- | ---: |
| Texture index from the packed position: two shifts, `and`, `or` | 4 |
| Texture byte load, colour-map byte load | 2 |
| Advance position | 1 |
| Pack two samples into a word and store it (5 per pair) | 2.5 |
| Loop count and branch (3 per pass) | 0.75 |
| **Total** | **10.25** |

- Every step is needed for the packed-coordinate format Doom uses. A hand version has the
  same count.
- 57% of the texture loads miss the cache (8,192 of 14,484 per frame). That is 2.9 ms of
  the loop's 6.8 ms and no instruction choice changes it.

### 3.2 Column loop (low detail, 16-bit paired store)

One pass writes four samples. It runs 2,914 times per frame and uses 35 instructions:

| Work | Instructions per sample |
| --- | ---: |
| Texture index: shift, `and` | 2 |
| Texture load, colour-map load | 2 |
| Advance position | 1 |
| Double the byte and store 16 bits | 3 |
| Loop (3 per pass) | 0.75 |
| **Total** | **8.75** |

Again the compiler's loop is what I would write by hand.

### 3.3 What would make the loops shorter (data layout, not assembly)

These change tables, not instruction selection, so C does them as well as assembly.
Estimates only; none is prototyped.

| Idea | Saves | Cost or risk |
| --- | --- | --- |
| Colour maps stored as 16-bit doubled values (`c * 0x101`), read with one 16-bit load | 2 of 8.75 instructions per column sample, 0.5 of 10.25 per span sample: about 0.5 ms | Each colour map grows from 256 to 512 bytes; the data cache is 4 KB, so colour-map misses will rise. Needs a second table for every light level. |
| Column position kept in the top bits (`frac << 9`, index `>> 25`) for 128-row textures | The `and`: 1 of 8.75 per sample, about 0.3 ms | Exact only when the height mask is 127; other heights keep the current loop. |

## 4. The code around the loops

### 4.1 Wall loop `R_RenderSegLoop`: first assembly candidate

- 659 columns per frame, 82 instructions per column.
- In v40 it does **15 loads from the stack per column** (10,102 per frame) plus 2,570
  stack stores. They are loop-invariant values: six flags (`markceiling`, `markfloor`,
  `segtextured`, `midtexture`, `toptexture`, `bottomtexture`), five step values, texture
  origins, the light table pointer.
- Cause: the loop has about 26 live values. GCC has 12 local registers and 4 global
  registers that survive a call, so the rest go to memory.
- What assembly can do that C cannot:
  - **A private calling convention.** The column kernel and `R_GetColumn` are leaf-like
    and under our control. If they preserve `g8`–`g13` and take arguments in fixed
    registers, the wall loop keeps 6 more values in registers across the calls.
  - **Flags in one register.** Six flags become one word tested with `bbs`/`bbc`. (C can
    also do this.)
  - **Two loops.** One-sided walls (`midtexture`) and two-sided walls need different
    values; separate loops need fewer registers each. (C can also do this.)
- Estimate: 13 of the 15 loads and about 15 instructions go away per column. That is
  8,600 cached loads and 10,000 instructions per frame: **about 1.0 ms**, of which the
  flag packing and loop split (C) give perhaps half.
- Smaller items in the same chain, all possible in C:
  - `R_WallColumnLow` loads `columnofs[2x]` and `columnofs[2x+1]` for each column and both
    miss 96% of the time (651 misses per frame, plus 217 in the plane path). The table holds `viewwindowx + i`;
    computing it saves about 0.2 ms.
  - `ylookup[y]` is `screen + (y + viewwindowy) * 320`; 661 misses per frame in the wall
    and plane paths together. A multiply instead of the load saves about 0.2 ms.

### 4.2 Plane chain: second assembly candidate

Per span (566 per frame):

| Function | Instructions per span | Loads per span |
| --- | ---: | ---: |
| `R_MakeSpans` (share) | 33 | 1 |
| `R_MapPlane` | 91 | 18 |
| `R_PlaneSpanLow` | 34 | 3 |
| `doom_span` entry, alignment, tail | 43 | — |
| **Total around the loop** | **about 200** | **22** |

The span loop itself averages 250 instructions per span, so the set-up is almost as
large as the work.

- 12 of the 22 loads are scalar globals that never change within a visplane: `viewwidth`,
  `viewheight`, `planeheight`, `basexscale`, `baseyscale`, `viewangle`, `viewx`, `viewy`,
  `fixedcolormap`, `planezlight`, `spanfunc`, `ds_source`, the `finecosine` pointer.
- The same range checks run three times (in `R_MapPlane`, `R_PlaneSpanLow`, and again as
  alignment tests in `doom_span`).
- 21,000 of the chain's instructions per frame are register moves that only pass
  arguments from one function to the next.
- `FixedMul` is inlined as an unsigned `emul` plus six instructions of sign correction.
  Several operands are known to be positive (`planeheight`, `yslope`, `distscale`), where
  the correction can be dropped. (C can do this with unsigned types.)
- An assembly routine that draws one whole visplane, with the globals loaded once into
  registers and the three functions merged, would need about 90 instructions and 6 loads
  per span.
- Estimate: 60,000 instructions and 6,800 loads per frame: **about 1.3 ms**.
- It is also the largest piece of work: `R_DrawPlanes`' column loop, `R_MakeSpans`,
  `R_MapPlane` and the span set-up, about 250 lines of assembly, and it must keep the
  flat-planes option working.
- Table misses in the chain that assembly does not touch, with C-level fixes:

  | Loads | Misses per frame | Fix | Saves |
  | --- | ---: | --- | --- |
  | `finesine[a]` and `finecosine[a]`, same index | 1,132 | Interleave the two tables, or read both with one two-word load | about 0.2 ms |
  | `cachedheight`, `cacheddistance`, `cachedxstep`, `cachedystep` for one row | 1,285 | One 16-byte record per row, read with `ldq` | about 0.2 ms |
  | `distscale[x]`, `xtoviewangle[x]` | 377 | One 8-byte record per column | about 0.05 ms |

### 4.3 Masked columns and sprites: third

- `R_DrawMaskedColumn` runs 141 times per frame, 110 instructions and 35 loads each, 18 of
  them scalar globals (`dc_*`, `sprtopscreen`, `spryscale`, `mfloorclip`, `mceilingclip`).
- Passing these as arguments (as `DOOM_DIRECT_ARGS` did for walls and planes) or writing
  the post loop in assembly saves about 2,500 loads per frame: **about 0.2 ms**.

### 4.4 Not worth assembly

- **Screen copy:** already `ldq`/`stq`; 1.8 ms of it is 4,000 unavoidable misses.
- **Game logic and BSP walk:** spread over hundreds of functions, none above 0.6 ms.
- **`FixedDiv`, `R_PointToAngle`, `R_ScaleFromGlobalAngle`:** together under 0.5 ms.

## 5. A finding that matters more than any assembly: the stack

The memory study found that the RTEMS task stack lies outside every data-cache template
on the card, so a stack load costs a full bus read (35 cycles in the model against 8).
The interpreter's default model treats the stack as cached. Counting stack accesses
separately (`--pin-stack`) gives:

| Build | Stack loads per frame | Extra time if the stack is uncached | Model, stack cached |
| --- | ---: | ---: | --- |
| v1 baseline | 5,467 | 1.5 ms | 39.7–49.1 ms |
| v40, all prototypes | **10,316** | **2.8 ms** | 30.6–35.1 ms |
| v41 = v40 with `DOOM_SEGLOOP_KEEP=` | **279** | 0.1 ms | 30.8–35.0 ms |
| v40 with four invariants kept local | 1,661 | 0.4 ms | 30.6–34.9 ms |
| v40 with eight invariants kept local | 5,274 | 1.4 ms | 30.5–34.8 ms |

- `DOOM_SEGLOOP_LOCALS` copies 24 loop-invariant globals into locals. GCC cannot keep
  them in registers and spills them. On the card as it runs today that moves loads from
  cached static data to the uncached stack: **the prototype is likely a loss on hardware
  unless the stack is cached.**
- `DOOM_SEGLOOP_KEEP=` (empty list) leaves the six loop-carried values in locals and
  reads the invariants from their globals. Instructions and total loads are unchanged;
  global misses rise by about 1,200 per frame (0.3 ms). Net against v40 on an uncached
  stack: **about 2.4 ms faster**.
- Frames are identical to host-native on all three walks (168, 400 and 2,000 frames).
- The option takes a comma list of names to keep local, so the card can try the
  intermediate sets.
- With the arena-stack kernel experiment (`DOOM_EXP_ARENA_STACK`) the stack becomes
  cached and v40 and v41 are within 0.2 ms of each other. The two are alternatives for
  this loop; the arena stack also helps the other 279 loads and all stack stores.
- It is in `tools/all-prototypes.patch`; with no option set the build is unchanged.

## 6. Recommended order

| Step | Change | Kind | Modelled gain per frame | Work |
| --- | --- | --- | --- | --- |
| 1 | `DOOM_SEGLOOP_KEEP=` or the arena stack | C option / kernel experiment | 2.4 ms on today's card | Done offline (section 7); needs a card A/B |
| 2 | `columnofs`, `ylookup` computed; sine/cosine and plane-cache records merged | C, data layout | about 0.8 ms estimated, 1.4 ms in the model once built | Done offline (section 7) |
| 3 | Wall loop: flags in one word, one-sided and two-sided loops | C | about 0.5 ms estimated, 0.3 ms built (split only; the flag word loses) | Done offline (section 7) |
| 4 | Wall loop in assembly with a private convention for the column kernel | Assembly | about 0.5 ms more | Medium |
| 5 | Whole-visplane routine in assembly | Assembly | about 1.3 ms | Large |
| 6 | Masked column arguments | C or assembly | about 0.2 ms | Small |
| 7 | 16-bit colour maps, top-bit column position | Data layout | 0.5–0.8 ms, uncertain | Medium; cache risk |

- Steps 1–3 and 6 need no assembly and give about 4 ms.
- Steps 4 and 5 are the real assembly work and give about 1.8 ms (5–6% of the frame).
- Run calibration (card session 2) before step 4. If a cached load costs 3 cycles
  instead of 8, steps 3–6 are worth about 40% of the figures above and step 5 is
  probably not worth 250 lines of assembly.

## 7. Steps 1–3 built and tested (C only)

Done after the study above. Data: [`results/c-steps-1-3.json`](results/c-steps-1-3.json).
All three are options in `tools/all-prototypes.patch`; with no option set the engine's
code and data sections are identical to the unpatched build.

| Option | What it does |
| --- | --- |
| `DOOM_SEGLOOP_KEEP=` | Step 1. Wall-loop invariants are read from their globals, not from stack copies. |
| `DOOM_TABLE_LAYOUT=view` | Step 2. `ylookup[y] + columnofs[x]` in the low-detail wall and span paths is computed from one base pointer (`(y<<8)+(y<<6)`). |
| `DOOM_TABLE_LAYOUT=sincos` | Step 2. `finecosine[a]` and `finesine[a]` come from one 8-byte record, read with a two-word load (`ldl`). The 64 KiB table is allocated from Doom's zone. |
| `DOOM_TABLE_LAYOUT=pcache` | Step 2. The four per-row plane caches are one 16-byte record, read with a four-word load (`ldq`, inline assembly on i960, plain C on the host). |
| `DOOM_SEGLOOP_SPLIT=split` | Step 3. Separate wall loops for one-sided and two-sided lines. |
| `DOOM_SEGLOOP_SPLIT=flags` | Step 3, **not recommended**. Six flags in one word. GCC spills the word to the stack. |

`DOOM_TABLE_LAYOUT=1` selects all three table changes.

### 7.1 Model results

Per frame, 168-frame walk. The model column adds 27 cycles for every stack load, as if
the task stack is uncached (the card today).

| Build | Instructions | Loads | Stack loads | Read misses | Model, ms |
| --- | ---: | ---: | ---: | ---: | --- |
| v40, all earlier prototypes | 648,720 | 137,806 | 10,316 | 40,288 | 33.4–37.9 |
| v41 = v40 + `DOOM_SEGLOOP_KEEP=` | 646,347 | 137,404 | 279 | 41,536 | 30.9–35.1 |
| v41 + `view` | 648,044 | 136,162 | 279 | 39,084 | 30.1–34.3 |
| v41 + `sincos` | 643,515 | 136,838 | 279 | 39,652 | 30.3–34.5 |
| v41 + `pcache` | 646,810 | 136,504 | 279 | 40,219 | 30.4–34.6 |
| v41 + `split` | 645,139 | 136,602 | 343 | 40,513 | 30.5–34.7 |
| v41 + `flags` | 644,801 | 134,796 | 1,341 | 40,713 | 30.8–35.0 |
| v41 + `flags` and `split` | 644,621 | 134,871 | 2,283 | 40,775 | 31.0–35.3 |
| **v43 = v41 + all tables + `split`** | 646,734 | 133,893 | 343 | 36,791 | **29.4–33.6** |

- Step 1: 2.5 ms. Steps 2 and 3 together: a further 1.5 ms. **v43 is 4.0 ms (12%) below
  v40** on an uncached stack, and 1.3 ms below it if the stack is cached.
- The table changes did better than estimated (1.4 ms against 0.8 ms): removing those
  loads also stops them evicting other data from the 4 KB cache.
- The loop split gave 0.3 ms, less than the 0.5 ms estimated.
- The flag word is a small loss on an uncached stack. It stays in the patch only so the
  card can confirm that.
- Against the unoptimised baseline (v1, 41.1–50.6 ms with its 5,467 stack loads) v43 is
  29% to 34% lower.

### 7.2 Tests on v43

| Test | Result |
| --- | --- |
| i960 frames against host-native, walks of 168, 400 and 2,000 frames | identical |
| Host 32-bit build **with the options** against the host reference, same three walks | identical (this runs the non-i960 branch of the plane-cache code) |
| High detail, 168 frames | identical |
| Flat-planes option toggled on and off, against the baseline flat build | identical |
| Stock compiler: v43 options against v41 options | identical (both differ from host-native as every stock-compiler build does) |
| Default build, no option set | code and data sections identical to the unpatched tree |
| `pack_engine.py` | passes; 841,776 bytes of memory, 13,044 relocations, linker match |
| `admit.py --play --pingpong` | passes |
| Condition-code hazard scan on the linked image | no hit |
| Patch applies to a clean checkout | yes |
| Disassembly | `ldq` and `ldl` are present in `R_MapPlane`; no `ylookup`/`columnofs` load left in the two low-detail paths |

One failure on the way, kept as a finding: the first sine/cosine version used a 64 KiB
static table. The image grew to 907,216 bytes and `admit.py` refuses anything above
900,000. The table now comes from the zone at start-up, which costs 64 KiB of the 6 MiB
zone and one extra pointer load per span.

Not run: a sanitizer build, the emulator, the card.

### 7.3 Build line for v43

```sh
DOOM_DIRECT_ARGS=1 DOOM_STNUM_SKIP=1 DOOM_VISPLANE_ALIGN=1 DOOM_INLINE_FIXEDMUL=1 \
DOOM_COLUMN_REGARGS=1 DOOM_SEGLOOP_LOCALS=1 DOOM_SEGLOOP_KEEP= \
DOOM_TABLE_LAYOUT=1 DOOM_SEGLOOP_SPLIT=split \
DOOM_DEFS="-DDOOM_COLUMN_REGARGS -DDOOM_COLUMN_PAIR -DDOOM_SPAN_ALIGN -DDOOM_SPAN_LOWLOOP -DDOOM_SCREEN_QUAD" \
DOOM_HOT_OPT="-O2 -funroll-loops" DOOM_BASE_OPT=-O2 DOOM_PS_OPT=-O2 PLAT_OPT=-O2 \
python3 game/doom/play/accele160/build.py ...   # then tools/bal_rewrite.py
```

`DOOM_SEGLOOP_SPLIT` requires `DOOM_SEGLOOP_KEEP=` (empty) and `DOOM_DIRECT_ARGS`;
`DOOM_TABLE_LAYOUT` requires `DOOM_DIRECT_ARGS`. The builder asserts both.

## 8. Limits

- All gains are from the cost model; none is measured. The model has no cost for SDRAM
  row changes or instruction-cache misses.
- "Hand minimum" counts are my own instruction counts for a straightforward hand
  version, not assembled and tested code. No assembly routine was written in this study
  apart from the one `ldq` instruction of the plane-cache option.
- One scene type: the 168-frame start-area walk in low detail. High detail doubles the
  column and span loop work and makes the surrounding code relatively less important.
- The claim that the task stack is uncached comes from the manuals and the kernel's
  addresses, not from a card measurement.
