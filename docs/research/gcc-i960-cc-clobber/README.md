# GCC i960 condition-code bug: reproduced, fixed and measured (2026-11-29)

All work here is offline. No card, remote PC or flash was touched. The repository
toolchain (`toolchain.sh`) and all builders are unchanged; this directory only adds a
patch, tools and results.

## Result in one paragraph

The `R_PointOnSide` miscompile is a bug in GCC's i960 machine description, and a
13-line patch fixes it. A stock GCC 3.3.6 built here from the same sources and flags as
`toolchain.sh` reproduces the hardware evidence exactly: the optimized function is the
same 160 bytes, fails 2 of the 9 probe vectors, fails 1 of 9 with both scheduling
passes off, and passes all 9 at `-O0`. The patched compiler produces code that passes
all 200,009 test vectors. The same bug also miscompiles **five more Doom functions**
that the current engine still builds at `-Os`.

## Root cause

`gcc/config/i960/i960.md` describes the compare-and-branch instructions
(`cmpib*`/`cmpob*`) and the bit-branch instructions (`bbs`/`bbc`) as a bare
`(set (pc) ...)`. On the processor all of them overwrite the condition code (AC.cc).
Because the RTL does not say so, GCC believes the result of an earlier `cmpi`/`cmpo`
survives across such a branch. Stock output for `R_PointOnSide`
([results/R_PointOnSide-stock-Os.dis](results/R_PointOnSide-stock-Os.dis)):

```
1c: cmpi    g4,0          ; intended input of the later testg
20: cmpibl  g5,g0,L1      ; overwrites the condition code
24: b       L9
...
40: cmpi    g4,0
44: cmpibge g7,g1,L1      ; overwrites it again on the other path
48: L9: testg g6          ; consumes the wrong condition code
```

The patterns are identical in GCC 2.95.4, 3.2.3, 3.3.6 and 3.4.6, so no GNU release
has the fix.

## The patch

[gcc-3.3.6-i960-cc-clobber.patch](gcc-3.3.6-i960-cc-clobber.patch)
(SHA-256 `42516bab6b91e75f2824ce0b5a7bf8f7999ac6cf1e7a615849a8990027a4a89a`) adds
`(clobber (reg:CC 36))` to the six patterns: four `bbs`/`bbc` and two
compare-and-branch. Apply with `patch -p1` in the GCC source root.

- It applies cleanly to GCC 3.3.6, 3.4.6 and 3.2.3. It does not apply to 2.95.4
  (4 of 6 hunks fail; the patterns there lack the `%+` suffix).
- With the patch, `R_PointOnSide` stays 160 bytes; the `cmpi` simply moves after the
  branch ([results/R_PointOnSide-patched-Os.dis](results/R_PointOnSide-patched-Os.dis)).
- Total Doom text size is unchanged at every optimization level tested.

## Evidence

### 1. `R_PointOnSide`, executed in an interpreter

`tools/run_point.py` compiles the exact pinned DoomGeneric function with the repo's
flags (`-std=gnu99 -Os -fno-strict-aliasing -fcommon -mrp -ffreestanding -fno-builtin
-mold-align`) and runs it in `tools/i960mini.py` against the C semantics. The vectors
are the 9 from `game/doom/runtime/startup/branch_probe.py` plus 200,000 random ones.

| Compiler and flags | 9 probe vectors failing | Failures of 200,009 | Hardware result recorded in CLAUDE.md |
| --- | --- | --- | --- |
| stock `-Os` | 2 (vectors 0 and 5) | 25,025 | "optimized code fails 2/9" |
| stock `-Os`, both scheduling passes off | 1 (vector 0) | 17,542 | "scheduling disabled still fails 1/9" |
| stock `-O0` | 0 | 0 | "`-O0` passes 9/9" |
| **patched `-Os`** | **0** | **0** | not yet run on the card |

### 2. Other Doom functions

`tools/cc_hazard_scan.py` finds every place where a condition-code consumer
(`test*`, `b<cc>`, `sel*`, ...) is reached from a compare-and-branch or `bbs`/`bbc`
with no compare in between. GCC never emits that on purpose, so each hit in compiler
output is a miscompile on that path. All 80 Doom objects were compiled with both
compilers ([results/doom-*-summary.json](results/)):

| Level | Functions the stock compiler miscompiles | Patched |
| --- | --- | --- |
| `-Os` (the engine default) | `R_PointOnSide`, `R_PointOnSegSide`, `P_PointOnLineSide`, `P_PointOnDivlineSide`, `P_DivlineSide`, `WI_updateShowNextLoc` | none |
| `-O1` | `R_PointOnSegSide` | none |
| `-O2` | `R_PointOnSegSide`, `P_PointOnLineSide`, `WI_updateShowNextLoc` | none |
| `-O3` | `R_PointOnSegSide`, `P_PointOnLineSide`, `WI_updateShowNextLoc` | none |

`tools/diff_side_functions.py` then ran the real object code of the five side-test
functions on 60,000 random inputs each, comparing against the stock `-O0` build
([results/side-functions-differential.json](results/side-functions-differential.json)):

| Function | Used for | Stock `-Os` wrong | Patched `-Os` wrong |
| --- | --- | --- | --- |
| `R_PointOnSide` | BSP traversal | 7,544 | 0 |
| `R_PointOnSegSide` | sprite and seg clipping | 7,544 | 0 |
| `P_PointOnLineSide` | movement and collision | 7,544 | 0 |
| `P_PointOnDivlineSide` | path traversal, line attacks | 7,544 | 0 |
| `P_DivlineSide` | line of sight | 2,812 | 0 |

All failures are on axis-aligned lines (`dx == 0` or `dy == 0`); half of the random
inputs are axis-aligned by construction. `WI_updateShowNextLoc`
(`snl_pointeron = (cnt & 31) < 20`, the intermission "you are here" blink) was
confirmed by disassembly only.

The current engine works around only `R_PointOnSide` (built at `-O0` or replaced by
`--fast-point-side`). The other five are still built at `-Os`. **Untested hypothesis:**
`R_PointOnSegSide` may explain the "four known native pixel differences" between card
and native frames.

### 3. Code that is not affected

- **Repository binaries.** All 38 i960 ELF and object files in `artifacts/`
  (163,902 instructions: RTEMS, lwIP, newlib, handlers) have **zero** real hazards
  ([results/repo-binaries-scan.json](results/repo-binaries-scan.json)). The 28 raw hits
  are a constant table (`_k`) stored in `.text`. No Doom engine object is in the
  repository, so the engine itself was checked by recompiling (section 2).
- **newlib 1.11.0 libc** (327 objects at `-O2`): zero real hazards with either compiler.

## Limits

- The interpreter is a minimal model written for this check, not a hardware model.
  Its agreement with the three recorded hardware results (2/9, 1/9, 0/9) is the
  evidence that its condition-code rules are right.
- The patched compiler has not built a full RTEMS kernel or Doom engine, and nothing
  built with it has run on a card.
- The scanner disassembles constant tables in `.text` as code. It filters the obvious
  cases, and the remaining table hits (`_tantoangle`, `_shiftxform`, `___mprec_tens`)
  are identical for both compilers. Compare stock against patched, as
  `tools/summarize.py` does, to see real hits.
- `bbs`/`bbc` hazards were never observed in this code, so that half of the patch is
  untested in practice.
- Sources came from Ubuntu's repackaged upstream tarballs (hashes in
  [../I960-RESEARCH-20261129.md](../I960-RESEARCH-20261129.md) §11), not ftp.gnu.org.

## Reproduce

The scripts expect a scratch directory laid out as below; adjust paths as needed.

```
SCRATCH/tc/        build_stock.sh, build_patched.sh        -> tc/stock, tc/patched
SCRATCH/patch/     gcc-3.3.6-i960-cc-clobber.patch
SCRATCH/g33/, bu/  GCC 3.3.6 and binutils 2.27 source archives
SCRATCH/repro/     the Python tools; src/ = artifacts/doom-m1-20261011/doomgeneric-source.tar.gz
                   nl/ = newlib-1.11.0 from artifacts/rtems-20261011/sources (with its rtems diff)
                   work/point.c = header + R_PointOnSide body (see branch_probe.py)
```

```
tc/build_stock.sh && tc/build_patched.sh            # needs gcc, bison, flex, texinfo
cd repro
python3 run_point.py ../tc/stock/bin/i960-coff- stock
python3 run_point.py ../tc/patched/bin/i960-coff- patched
./build_doom_both.sh /path/to/i960-rtems -Os
python3 summarize.py ../tc/stock/bin/i960-coff-objdump work/doom-Os-stock work/doom-Os-patched out.json
python3 diff_side_functions.py ../tc           # needs work/doom-O0-stock/{p_maputl,p_sight,r_main}.o
python3 cc_hazard_scan.py ../tc/stock/bin/i960-coff-objdump any.elf any.o image.bin
```

## Suggested next steps (not done here)

1. Add the patch step to `toolchain.sh` on the build host, behind an opt-in switch, and
   rebuild the toolchain into a separate prefix.
2. Rebuild the Doom engine with it. Run the existing card probe
   (`branch_probe.py`, 9 and 1,024 vectors) and the `point_side` oracle.
3. Compare card frames against native again. If the four pixel differences disappear,
   the `R_PointOnSegSide` hypothesis is confirmed and the `-O0` workaround can go.
4. Run `cc_hazard_scan.py` over every object of each new kernel and engine build as a
   standing gate.
