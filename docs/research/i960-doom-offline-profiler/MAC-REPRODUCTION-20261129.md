# Mac reproduction of the Claude Doom profiler findings

Date: 2026-11-29. Host: Apple Silicon Mac, macOS, OrbStack Ubuntu 22.04 amd64 container for the old i960 toolchain, native macOS PyPy for the instruction interpreter. The run used only local images and WAD files; no card or remote PC was touched.

Claude's branch was merged through `cc2f9c55`. The toolchain was built from GCC 3.3.6 with the condition-code clobber, host64 literal, and leaf-procedure return patches, binutils 2.27, and newlib 1.11.0. Engine/platform sources were copied to a scratch tree and patched with `tools/all-prototypes.patch`; the project checkout was not patched. The engine used the AcceleRAID play configuration and the platform used direct frame, persistent play, double buffer, checkpoints, and CPU/frame/WAD profiling. The low-detail optimized builds also used `-O2`, hot-file loop unrolling, fast memory, paired column stores, span alignment, register column arguments, wall-loop locals, direct wall/span arguments, inline `FixedMul`, aligned visplanes, and the status-bar redraw change. v37 additionally used `DOOM_SPAN_LOWLOOP`. The ELF `bal` rewrite changed 395 call sites in v37.

The project's pinned `freedoom-0.13.0.zip` has SHA-256 `3f9b264f3e3ce503b4fb7f6bdcb1f419d93c7b546f4df3e874dd878db9688f59`; its `freedoom1.wad` has SHA-256 `7323bcc168c5a45ff10749b339960e98314740a734c30d4b9f3337001f9e703d`. Both were verified locally. The Ubuntu WAD used for the initial replay has SHA-256 `5920dd3f11264075dd1488e57b2617c89da71a425491306718c181de3ecdc8cd`.

## Observed results

| Run | Frames equal to patched baseline | Instructions/frame | Loads/frame | Stores/frame | Calls/frame |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock compiler, low detail, Ubuntu WAD | 75/168 | 850,703 | 171,452 | 94,531 | 11,534 |
| Three-patch compiler, low detail, Ubuntu WAD | 168/168 | 852,089 | 170,844 | 94,209 | 11,478 |
| v35 optimized, low detail, Ubuntu WAD | 168/168 | 693,391 | 141,806 | 48,455 | 6,368 |
| Three-patch compiler, low detail, pinned WAD | 168/168 | 852,089 | 170,844 | 94,209 | 11,478 |
| v37 optimized, low detail, pinned WAD | 168/168 | 656,723 | 141,806 | 48,455 | 6,368 |
| v37 + four-word screen copy, pinned WAD | 168/168 | 648,720 | 137,806 | 44,455 | 6,369 |
| Above + column prefetch, pinned WAD | 168/168 | 660,302 | 139,464 | 44,455 | 6,369 |

The pinned and Ubuntu WADs produced identical hashes for all 168 baseline frames. The stock and three-patch compiler comparison reproduced the reported 75/168 stock agreement. The new v37 instruction, load, store, and call counts match Claude's reported values after rounding.

The multi-word prototypes added in `48df2159` also match the committed instruction/load/store counts. The quad-copy image rewrote 394 calls. For the column-prefetch image the emulator predicts 40,951 read misses/frame when an `ldq` validates one word, and 36,756 when it validates all four. Both modes rendered the same 168 frames. The reported values were 40,803 and 36,615; this Mac replay also found modest cache-miss count differences in earlier variants. The direction of the model effect is the same: prefetch loses roughly 0.5 ms/frame under the first assumption and gains roughly 0.6 ms/frame under the second, relative to the quad-copy image. The card's actual cache-fill behavior remains unmeasured.

On the seeded 2,000-frame `tools/keys3.txt` walk, the three-patch baseline produced 1,249 distinct frames. v35 with the Ubuntu WAD and v37, quad copy, and quad copy plus prefetch with the pinned WAD each matched all 2,000 baseline hashes and produced 1,249 distinct frames. Thus the pinned WAD also gave the same hashes on this longer walk. The newly merged card-session plan remains a proposal; nothing from it was run on hardware.

For high detail, the stock compiler matched the three-patch baseline on 74/168 frames. The optimized build matched the patched baseline on 168/168 frames. Our high-detail instruction counts were 1,238,517 baseline and 1,017,260 optimized. These are not the report's 1,234,110 and 1,013,090 because this replay used the third leaf-return compiler patch for both high-detail images; loads, stores, calls, and hash agreement are consistent with the report.

The cache-miss counts vary slightly from the committed report although instruction and memory-operation counts match. This is an emulator cost-model detail; no physical card timing was measured here. The modeled v37 interval is 32.4–37.3 ms/frame, not a measured FPS result.

## Local artifacts

The scratch workspace is `/Users/mit/Documents/i960-doom-repro-20261129`. It contains toolchain builds, copied source, verified WADs, build scripts, image objects, and full emulator JSON profiles under `var/`. These generated files are deliberately outside Git. To replay an image on this Mac, use `run-mac.sh NAME 168 keys.txt /Users/mit/Documents/i960-doom-repro-20261129/wad-pinned/freedoom1.wad`. The script links the i960 object with the locally built cross linker and runs `tools/doomrun.py` in native macOS PyPy.

## 2026-11-30: Jx cache, SDRAM, high detail, and calibration replay

After merging Claude's commits through `fb5c53c4`, the same Mac replayed 168 frames with the pinned WAD and the new `--jx --sdram --sdram-layout card` model. Every frame hash matched the earlier run. The table rounds the post-warm-up per-frame counters; `row changes` is the sum of `pg_rd`, `pg_wr`, and `pg_if`.

| Image | Instructions | Data bus reads | Data bus writes | Instruction fetches | Row changes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Three-patch baseline | 852,089 | 45,256 | 94,209 | 7,677 | 58,848 |
| v37 | 656,723 | 45,092 | 48,455 | 3,223 | 48,553 |
| v37 + quad copy | 648,720 | 40,468 | 44,455 | 3,242 | 48,051 |
| v37 + quad copy + column prefetch | 660,302 | 37,544 | 44,455 | 3,219 | 40,942 |

Moving the quad-copy image's screen buffer to the other modeled leaf with `--sdram-layout card-screen` reduced modeled row changes from 48,051 to 46,351, with identical frames and instruction counts. The committed report gives 48,475 and 46,847 for its corresponding builds. Bus and row counts are close but not identical; the locally rebuilt images may have different layouts, and the exact source of the difference was not isolated. These counters are properties of the emulator model, not measurements of the card's SDRAM timing.

The latest high-detail image, with quad copy and column prefetch, reproduced the committed result exactly after rounding: 1,033,526 instructions, 96,710 stores, and 9,000 calls per frame, with 168/168 hashes equal to the patched high-detail baseline.

The current prototype patch built with `PLAT_DEFS='-DDOOM_CALIB2 -DC2_READ_ECC_CONTROL'`. A 36-frame emulator replay yielded 36 valid records covering all 34 cases; every result word matched `results/calib2-counts.json`. The five decoded register values came from explicit `--poke` inputs (`0x1534=14`, `0x1504=4`, `0x150c=0x80000004`, `0x1510=0x80000004`, `0x1640=2`). They are synthetic and say nothing about the installed card. The emulator's virtual timer did not advance during each calibration loop, so its zero cycle estimates are not hardware timing evidence. Full profiles, trailers, and logs remain in the scratch workspace's `var/` directory.

## Stationary-scene performance estimate

The Mac replayed the pinned WAD's stationary E1M1 start view through frame 31, with no key events. The comparison window was frames 12–31 (`--warm 11 --keys '' --jx`). All 31 frames were pixel-identical across the four images. The following times use the project's card-fitted instruction/load/store cost model, not the Mac's emulator execution speed.

| Image | Instructions/frame | Loads | Stores | Data read misses | Model ms/frame |
| --- | ---: | ---: | ---: | ---: | ---: |
| Three-patch baseline | 1,058,534 | 217,903 | 119,601 | 52,688 | 49.2–61.2 |
| v37 | 822,722 | 180,375 | 59,395 | 52,761 | 40.1–46.0 |
| v37 + quad copy | 814,719 | 176,375 | 55,395 | 48,138 | 38.2–43.8 |
| v37 + quad copy + prefetch | 830,776 | 178,560 | 55,395 | 45,016 | 37.8–43.3 |

The final image saves 11.5–17.9 modeled milliseconds per frame against the baseline, comparing each store-cost assumption with itself. The accepted card's stationary textured run measured 17.975 FPS, or 55.63 ms per frame (`artifacts/current/accele160-flat-20261018/README.md`). If that run's other per-frame costs stay constant, subtracting the modeled saving gives approximately 22.6–26.5 **card-produced** FPS. This is a conditional forecast, not a measured result. The baseline image here uses the patched compiler, while the accepted card image did not. The model does not charge separately for SDRAM row changes, ECC read-modify-write, instruction prefetch, browser transport, or scheduling changes. Profiles and logs are saved as `var/*-static.json` and `var/*-static.log` in the scratch workspace.

## Replay of the kernel experiments at 8263e070

The pinned-WAD 168-frame walk reproduced the reported stack loads/stores per frame (frames 9–168): 5,467/5,052 for the three-patch baseline and 10,316/2,686 for the optimized quad-copy image. Each image also completed the seeded 2,000-frame walk through the compiled arena-stack trampoline. Every frame hash matched its previous direct-entry replay.

With both stock and patched GCC, both libc variants passed 11,212 cases each. The 64-frame trampoline test preserved frame hashes and both guards, with a 2,688-byte deepest frame. Synthetic depths 600 and 5,000 triggered the expected overflow stop. Both kernel builds passed all 12 modeled register checks for cache configuration and BIU prefetch. These runs exercise compiled routines. Full RTEMS interrupt and STOP/rearm behavior and the frame-time benefit still need measurement. Logs and long-walk receipts are in the local scratch directory `kexp.EqRngE` and `var/kernel-target-replay.log`.

### Estimated gain from caching the Doom stack

On the 168-frame walk, the Jx cache model counted about 5 stack read misses per frame for the baseline and 310 for the quad-copy build. At 100 MHz, converting an uncached load (35 cycles) to a cache hit (8 cycles) saves 0.27 µs in the card-fitted model. Applying that saving to the stack loads that hit gives:

| Build | Estimated direct stack-load saving per frame |
| --- | ---: |
| Three-patch baseline | (5,467 − 5) × 0.27 µs ≈ 1.47 ms |
| Optimized quad-copy | (10,316 − 310) × 0.27 µs ≈ 2.70 ms |

At an illustrative starting rate of 18 card FPS, those savings would give 18.5 and 18.9 FPS respectively if other frame costs stay fixed. Cache evictions from relocating the stack can change the net gain. The earlier stationary-scene forecast of 22.6–26.5 card FPS already assumes a cached stack.

### Wall loop and table layouts at c4216bc4

Using the pinned WAD, patched GCC, Jx model and stack counters, v43 matched the local v40 pixel hashes on all three walks (168, 400 and 2,000 frames). v41 also matched v40 on the short walk. For frames 9–168 the local results were:

| Image | Instructions/frame | Stack loads/frame | Data read misses/frame | Modeled ms/frame with uncached stack |
| --- | ---: | ---: | ---: | ---: |
| v40 | 648,720 | 10,316.5 | 40,021 | 33.36–37.81 |
| v41 | 646,347 | 278.9 | 40,449 | 30.56–34.76 |
| v43 | 646,734 | 343.5 | 37,077 | 29.42–33.63 |

The instruction and stack counts reproduce Claude's results to the precision reported. Cache misses differ slightly (Claude recorded 36,791 for v43). Matching the store-cost assumptions gives a modeled v43 saving of 3.94–4.18 ms/frame against v40. These comparisons use local emulator frames as the reference. The individual table switches and physical card performance were outside this replay. Full profiles are in the local reproduction workspace under `asm43.5Cy1AN/`.
