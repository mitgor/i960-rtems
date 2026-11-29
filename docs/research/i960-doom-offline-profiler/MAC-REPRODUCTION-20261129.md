# Mac reproduction of the Claude Doom profiler findings

Date: 2026-11-29. Host: Apple Silicon Mac, macOS, OrbStack Ubuntu 22.04 amd64 container for the old i960 toolchain, native macOS PyPy for the instruction interpreter. The run used only local images and WAD files; no card or remote PC was touched.

Claude's branch was merged through `4228e71b`. The toolchain was built from GCC 3.3.6 with the condition-code clobber, host64 literal, and leaf-procedure return patches, binutils 2.27, and newlib 1.11.0. Engine/platform sources were copied to a scratch tree and patched with `tools/all-prototypes.patch`; the project checkout was not patched. The engine used the AcceleRAID play configuration and the platform used direct frame, persistent play, double buffer, checkpoints, and CPU/frame/WAD profiling. The low-detail optimized builds also used `-O2`, hot-file loop unrolling, fast memory, paired column stores, span alignment, register column arguments, wall-loop locals, direct wall/span arguments, inline `FixedMul`, aligned visplanes, and the status-bar redraw change. v37 additionally used `DOOM_SPAN_LOWLOOP`. The ELF `bal` rewrite changed 395 call sites.

The project's pinned `freedoom-0.13.0.zip` has SHA-256 `3f9b264f3e3ce503b4fb7f6bdcb1f419d93c7b546f4df3e874dd878db9688f59`; its `freedoom1.wad` has SHA-256 `7323bcc168c5a45ff10749b339960e98314740a734c30d4b9f3337001f9e703d`. Both were verified locally. The Ubuntu WAD used for the initial replay has SHA-256 `5920dd3f11264075dd1488e57b2617c89da71a425491306718c181de3ecdc8cd`.

## Observed results

| Run | Frames equal to patched baseline | Instructions/frame | Loads/frame | Stores/frame | Calls/frame |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock compiler, low detail, Ubuntu WAD | 75/168 | 850,703 | 171,452 | 94,531 | 11,534 |
| Three-patch compiler, low detail, Ubuntu WAD | 168/168 | 852,089 | 170,844 | 94,209 | 11,478 |
| v35 optimized, low detail, Ubuntu WAD | 168/168 | 693,391 | 141,806 | 48,455 | 6,368 |
| Three-patch compiler, low detail, pinned WAD | 168/168 | 852,089 | 170,844 | 94,209 | 11,478 |
| v37 optimized, low detail, pinned WAD | 168/168 | 656,723 | 141,806 | 48,455 | 6,368 |

The pinned and Ubuntu WADs produced identical hashes for all 168 baseline frames. The stock and three-patch compiler comparison reproduced the reported 75/168 stock agreement. The new v37 instruction, load, store, and call counts match Claude's reported values after rounding.

On the seeded 2,000-frame `tools/keys3.txt` walk, the three-patch baseline produced 1,249 distinct frames. Both v35 with the Ubuntu WAD and v37 with the pinned WAD matched all 2,000 baseline hashes and each produced 1,249 distinct frames. Thus the pinned WAD also gave the same hashes on this longer walk.

For high detail, the stock compiler matched the three-patch baseline on 74/168 frames. The optimized build matched the patched baseline on 168/168 frames. Our high-detail instruction counts were 1,238,517 baseline and 1,017,260 optimized. These are not the report's 1,234,110 and 1,013,090 because this replay used the third leaf-return compiler patch for both high-detail images; loads, stores, calls, and hash agreement are consistent with the report.

The cache-miss counts vary slightly from the committed report although instruction and memory-operation counts match. This is an emulator cost-model detail; no physical card timing was measured here. The modeled v37 interval is 32.4–37.3 ms/frame, not a measured FPS result.

## Local artifacts

The scratch workspace is `/Users/mit/Documents/i960-doom-repro-20261129`. It contains toolchain builds, copied source, verified WADs, build scripts, image objects, and full emulator JSON profiles under `var/`. These generated files are deliberately outside Git. To replay an image on this Mac, use `run-mac.sh NAME 168 keys.txt /Users/mit/Documents/i960-doom-repro-20261129/wad-pinned/freedoom1.wad`. The script links the i960 object with the locally built cross linker and runs `tools/doomrun.py` in native macOS PyPy.
