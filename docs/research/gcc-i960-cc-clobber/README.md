# GCC 3.3.6 i960 compiler bugs: reproduced, fixed and measured (2026-11-29)

All work here is offline. No card, remote PC or flash was touched. The repository
toolchain (`toolchain.sh`) and all builders are unchanged; this directory only adds a
patch, tools and results.


## Update 2026-11-29: effect on rendered frames reproduced offline

The real AcceleRAID play engine was run in an interpreter with both compilers; see
[offline profiler](../i960-doom-offline-profiler/README.md), section 3.

- Built with the **patched** compiler, the i960 engine matches the host-native build on
  all 168 frames of a scripted walk, pixels and palette.
- Built with the **stock** compiler, 93 of 168 frames differ, starting with exactly four
  pixels at (140–141, 91–92). This is inside the region the repository records for the
  known native/card pixel differences.
- Replacing only `r_main.o` with the patched compiler's object removes every difference.
  `r_main.c` contains `R_PointOnSegSide`.
- Every patched-compiler variant tried (`-O2` everywhere, `-O3` and `-funroll-loops` on
  hot files, `R_PointOnSide` without the `-O0` workaround) renders the same 168 frames.

- On a second, 400-frame walk with firing and door use, the stock build matches native on
  only 24 frames and then diverges by tens of thousands of pixels. Patched `r_main.o`,
  `p_maputl.o` and `p_sight.o` together restore all 400 frames; `p_maputl.o` (collision)
  causes the large divergence.

This is still an interpreter result with an Ubuntu-packaged Freedoom WAD, not a card run.

### A third backend bug, latent: leaf procedures entered with `bal`

GCC 3.3.6 emits a `bal` entry for leaf procedures but, when the function's last block
falls off the end, emits only `ret` instead of `bx (gN)`. Entered with `bal`, such a
function returns to the caller's caller. 131 of 173 leaf procedures in Doom at `-Os`
are affected. The project's ELF toolchain never uses the `bal` entries, so this has no
effect today; it matters for COFF or b.out with `-mlink-relax` or any post-link `bal`
rewrite. `-mno-leaf-procedures` avoids it. Test and details:
[offline profiler](../i960-doom-offline-profiler/README.md), section 6.2.

**Patch:** [`gcc-3.3.6-i960-leafproc-return.patch`](gcc-3.3.6-i960-leafproc-return.patch)
(sha256 `bb3553be…6cac8`, applies after the other two; build with
[`tools/build_patched3.sh`](tools/build_patched3.sh)). It emits `bx (gN)` when the end of
a leaf procedure is reachable.

- Normal calls: 629 of 694 execution tests pass at `-Os` and `-O2`, the same as before.
- Every leaf call forced through `bal` ([`tools/torture_bal.py`](tools/torture_bal.py)):
  464 pass before the fix, 629 after.
- Doom built with it renders the same frames as host-native on both walks, with and
  without a load-time `callx`-to-`bal` rewrite.
- The three patches apply in order (condition code, 64-bit literal, leaf return) to a
  pristine GCC 3.3.6 and give exactly the tested sources.
  [`toolchain-patched.sh.diff`](toolchain-patched.sh.diff) (later run end to end offline: download, three patches, build and install, exit 0; see the profiler's `results/card-session-images.json`) is a proposed variant of
  `toolchain.sh` that applies them and installs into a separate prefix; it has not
  been run end to end, and `toolchain.sh` is unchanged.
- Six recommended flag sets show no new failure; see
  [`results/torture-leaf-fix-and-flags.json`](results/torture-leaf-fix-and-flags.json).

## Results in brief

Two independent compiler bugs were found and fixed in a scratch build. Neither fix is
in `toolchain.sh`, and nothing built with them has run on a card.

1. **Condition-code bug** (the `R_PointOnSide` miscompile). A stock GCC 3.3.6 built
   here from the same sources and flags as `toolchain.sh` reproduces the hardware
   evidence exactly: the optimized function is the same 160 bytes, fails 2 of the 9
   probe vectors, fails 1 of 9 with both scheduling passes off, and passes all 9 at
   `-O0`. A 13-line patch fixes it; the patched code passes all 200,009 test vectors.
   The same bug miscompiles **five more Doom functions** that the engine still builds
   at `-Os`.
2. **64-bit constant bug on 64-bit build hosts** (new). When this GCC is built on a
   64-bit host, a 64-bit constant whose low 32 bits are 0 to 31 loses its high half:
   `0x100000000LL` becomes `0`, and `0xc000000000000001LL` becomes `1`. A one-line patch
   fixes it. In the code checked here it changes libgcc's double-precision helpers and
   newlib's `strtoll`, but no Doom function. See
   [the section below](#second-bug-64-bit-constants-on-a-64-bit-build-host).

GCC's own execution test suite (694 tests, run in the interpreter) shows no regression
from either patch at any optimization level, and 15 to 18 more tests passing per level
with both.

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

## Second bug: 64-bit constants on a 64-bit build host

**Cause.** `gcc/config/i960/i960.h` defines the literal constraint as
`((unsigned) (VALUE)) <= 31`. `VALUE` is a `HOST_WIDE_INT`, which is 64 bits on an
x86-64 build host, and the cast keeps only the low 32 bits. Any 64-bit constant whose
low word is 0 to 31 therefore matches the "small literal" alternative of the 64-bit
move pattern and is emitted as `movl <literal>`, which zeroes the high word.

**Demonstration** ([tools/host64_constants.c](tools/host64_constants.c)), stock
compiler at `-O0` and `-O2`:

| Source constant | Stock output | Correct |
| --- | --- | --- |
| `0xc000000000000001LL` | `movl 0x1,g0` (value 1) | high word `0xc0000000`, low word 1 |
| `0x100000000LL` | `movl 0x0,g0` (value 0) | high word 1, low word 0 |
| `x + 0x100000001LL` at `-O0` | adds 1 | adds `0x100000001` |
| `0x123456789abcdef0ULL`, `-1LL`, `0x80000000LL` | correct | |

Constants in initialized data are correct; only constants loaded by code are affected.

**Patch.** [gcc-3.3.6-i960-host64-literal.patch](gcc-3.3.6-i960-host64-literal.patch)
(SHA-256 `fbf19a5b9a86cd07f61d076abd41ecddd175408682e87eae38d403fcfe558e32`) changes the
cast to `unsigned HOST_WIDE_INT`.

**What it changes** (objects whose code differs once the fix is added, `tools/cmpdirs.py`):

| Code | Objects changed | Meaning |
| --- | --- | --- |
| Doom, 80 objects at `-Os` | none (two objects differ only in an embedded path string) | Doom itself is not affected |
| newlib 1.11.0 libc, 327 objects | `strtoll_r` | `strtoll` limits are wrong with the stock compiler |
| libgcc, 99 objects | `_mul_df`, `_div_df`, `_unpack_df` | double-precision soft-float multiply, divide and unpack are wrong in the stock-built libgcc |

Doom objects reference `___ltdf2`, `___extendsfdf2` and `___truncdfsf2` (in `g_game`,
`m_config` and `v_video`), which use the affected unpack routine. Whether any path that
matters at run time reaches them was not checked. The archived kernels checked
(`rtems-ipv6` and the Doom first-frame kernel) link none of the affected routines.

A read of the rest of the backend for the same kind of 32-bit cast found no other case
that produces wrong code. `power2_operand` does miss the `setbit 31` form for
`0x80000000` on a 64-bit host, which only costs an instruction.

**To check the real toolchain** on the build host: `file` on its `cc1` shows whether it
is a 64-bit program, and compiling `tools/host64_constants.c` with `-S` shows the
`movl 0x1` and `movl 0x0` lines if the bug is present.

## GCC execution test suite

`tools/torture.py` runs the 694 `gcc.c-torture/execute` tests shipped with GCC 3.3.6,
linked against a small C support file and libgcc, in the interpreter
([results/torture-summary.json](results/torture-summary.json)). 39 tests do not compile
for this target and 7 to 11 do not link.

| Level | Stock passes | With CC patch | With both patches | Regressions |
| --- | --- | --- | --- | --- |
| `-O0` | 611 | 611 | 626 | 0 |
| `-O1` | 613 | 613 | 629 | 0 |
| `-Os` | 611 | 613 | 629 | 0 |
| `-O2` | 611 | 613 | 629 | 0 |
| `-O3` | 624 | 625 | 631 | 0 |

- The CC patch fixes `20020529-1` and `20030120-1`.
- The constant patch fixes 15 tests at `-O0`, mostly `long long` and `double` tests.
- About 20 tests still fail with both patches. Most use `long double`, which this
  soft-float configuration does not support. The rest were not examined:
  `20020412-1`, `920428-2`, `bitfld-1`, `eeprof-1`, `builtin-constant` (optimized
  levels only) and three that hit the step limit. `bitfld-1` tests a C front-end
  promotion rule, so it is probably not specific to this target. `20020418-1` and `built-in-setjmp`
  stop on things the interpreter does not model.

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
- The test-suite pass counts depend on the interpreter and the small support library,
  so they are a comparison between compilers, not an absolute quality score.
- Whether the build host's real toolchain is a 64-bit program was not checked from here.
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
tc/build_patched2.sh                                # both patches -> tc/patched2
cd repro
python3 run_point.py ../tc/stock/bin/i960-coff- stock
python3 run_point.py ../tc/patched/bin/i960-coff- patched
./build_doom_both.sh /path/to/i960-rtems -Os
python3 summarize.py ../tc/stock/bin/i960-coff-objdump work/doom-Os-stock work/doom-Os-patched out.json
python3 diff_side_functions.py ../tc           # needs work/doom-O0-stock/{p_maputl,p_sight,r_main}.o
python3 cc_hazard_scan.py ../tc/stock/bin/i960-coff-objdump any.elf any.o image.bin
python3 torture.py ../tc/patched2/bin/i960-coff- ../tc/gcc-3.3.6/gcc/testsuite/gcc.c-torture/execute out.json -Os
python3 cmpdirs.py ../tc/stock/bin/i960-elf-objcopy dirA_or_libA.a dirB_or_libB.a
```

## Suggested next steps (not done here)

1. Add both patches to `toolchain.sh` on the build host, behind an opt-in switch, and
   rebuild the toolchain and its libgcc into a separate prefix.
2. Rebuild the Doom engine with it. Run the existing card probe
   (`branch_probe.py`, 9 and 1,024 vectors) and the `point_side` oracle.
3. Compare card frames against native again. If the four pixel differences disappear,
   the `R_PointOnSegSide` hypothesis is confirmed and the `-O0` workaround can go.
4. Run `cc_hazard_scan.py` over every object of each new kernel and engine build as a
   standing gate.
