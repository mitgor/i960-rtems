# Accele160 Frame FNV Hoist

This RAM1 Doom II runner uses the RC1 engine and loads the FNV prime and byte mask into registers once per staged frame. Build it with the RC1 runner command plus `--hoist-frame-fnv`. Building without the flag reproduced the published RC1 RAM1 payload byte for byte.

| Per 65,536-byte frame | RC1 | Hoisted |
| --- | ---: | ---: |
| Guest instructions in the staging loop | 327,779 | 295,013 |
| Loads of the prime | 16,384 | 1 |
| Loads of the byte mask | 16,384 | 1 |
| FNV multiplies | 65,536 | 65,536 |
| Source word reads / staging word writes | 16,384 / 16,384 | 16,384 / 16,384 |

The measured interval includes loading the hoisted constants. The new runner materializes the prime in g7 at offset 0x7bc and the mask in g0 at 0x7c4. Its inner loop begins at 0x7e0. Both runners reach the first publication fence at 0x840. The saving was 32,766 guest instructions on every frame, or 9.996% of the staging loop. End-to-end FPS awaits a hardware comparison.

The interpreter ran both published code slices on 168 complete slots from the RC1 Doom II replay and two synthetic inputs. The harness compared all sixteen staged pages with each input, checked every intervening gap, and verified the full 65,536-byte FNV-1a against an independent bytewise calculation. The complete checksum sequence also matched between builds. The test covers the palette and trailer along with the pixels. It excludes host PCI reads, publication fences and ACK wait time. [Comparison receipt](replay.json) · [Harness](../../../docs/research/i960-doom-offline-profiler/tools/frame_stage_hoist.py)

To repeat the synthetic checks, run `python3 docs/research/i960-doom-offline-profiler/tools/frame_stage_hoist.py` in the checkout. For the full replay, pass the 168 ordered slot dumps as positional arguments. Use RC1’s native 168-frame replay, keys.txt, 4 KiB WAD reads and both rotating buffers. In a scratch copy of doomrun.py extend the existing --dump-frame slice from 64,768 to 65,536 bytes to include the trailer. No WAD or game frame data is bundled.

On the physical card, run the RC1 benchmark first and this directory’s benchmark.sh on a separate fresh boot with the same WAD and stationary MAP01 scene. The current host checks every frame before ACK. A future sampled or unchecked display mode needs explicit agreement between the runner and the host, independent of payload and WAD integrity checks.
