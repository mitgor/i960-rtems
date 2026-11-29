# Accele160-Doom-v43-RC1

**Test the RAM1 Doom II build first on the native-firmware Slot 5 card.** This release uses a volatile upload and requires no firmware update. The second build pairs the optimized renderer with an experimental RTEMS kernel for the existing firmware-injection setup.

## Native ROM and Doom II

On the Linux host, use a checkout of this release and the previously tested Doom II WAD. Start on a fresh card boot with the sole RAM1-capable AcceleRAID 160 in Slot 5 at 0000:37:09.1, unbound from Linux storage drivers. Stop any prior game owner and reset the card between runs. From the repository root, supply the actual WAD path and a new receipt directory.

```sh
sudo artifacts/current/accele160-doom-v43-rc1/benchmark.sh "/path/to/doom2.wad" "$HOME/doom-v43-rc1-run1"
```

Open http://192.168.2.80:8088/ during the run. Leave MAP01 stationary for the first comparison. The launcher checks each transferred frame, stops at 256 frames and writes receipt.json. Look for the clean RAM1 return 0x9601b001 and compare fps_frames_40_200 and capture_ms_mean_40_200. The earlier cached-engine stationary run measured **16.48 FPS** over that window with **9.92 ms** mean host capture time. Keep the same native C frame-checksum library mode for both runs. The new build's board FPS is pending.

The 462,848-byte page image includes the continuous runner and Doom II engine. The engine starts at 0xc0810000 with a memory span of 841,904 bytes, leaving 10,064 bytes before the arena. The card and host continue using the lower uncached exchange pages. The launcher verifies the payload, mode, board identity and WAD before starting the game.

## RTEMS kernel and Freedoom

The separate persistent RTEMS build uses the firmware-injection transport and its pinned Freedoom 1 WAD. It includes word-at-a-time kernel memory routines, a 64 KiB cached engine stack, a temporary cache mapping for kernel data and stacks, and instruction prefetch with restoration on exit. The native ROM benchmark above exercises its existing RAM1 runtime. Its receipt measures the renderer and RAM1 path only.

On a host already provisioned for the injection workflow, create a fresh bundle from this release and the verified inputs from the previous working injection bundle. Packaging runs offline and needs the matching Linux driver modules, firmware handler and WAD from that bundle.

```sh
release=artifacts/current/accele160-doom-v43-rc1
bash "$release/prepare-rtems.sh" "/path/to/working-injection-bundle" "$HOME/doom-v43-rc1-rtems"
```

On the compatible injection card, use its normal launcher with the new bundle.

```sh
sudo python3 game/doom/play/accele160/launch.py start --bundle "$HOME/doom-v43-rc1-rtems" --max-frames 256
```

The kernel, staged image, engine, relocations and identity header are prebuilt. The final injection bundle depends on the host's existing inputs. Hardware validation of the combined kernel switches is pending.

## Changes and offline evidence

The build combines the split wall loop, direct arguments, selective locals, inline fixed-point multiplication, paired column writes with source prefetch, aligned spans, quad screen copies, view-address calculation, paired sine/cosine tables and grouped plane-cache entries. Both engines use patched3 GCC, targeted hot-loop unrolling and the verified leaf-call rewrite. The browser stream retains per-frame integrity checking.

| Same input trace, frames 9–168 | v20 guest instructions/frame | RC1 guest instructions/frame | Reduction |
| --- | ---: | ---: | ---: |
| Doom II MAP01 | 550,567 | 423,465 | 23.1% |
| Freedoom | 852,166 | 658,399 | 22.7% |

Both runs matched the corresponding v20 reference on **168/168 pixel hashes**, including startup, with the card’s 4 KiB WAD read limit. The Doom II replay made 3,246 reads, matching the prior card benchmark. The interpreter executes the engine with host service hooks. It does not measure end-to-end card FPS, physical PCI transfer time or complete RTEMS boot. The linker independently verified engine relocation at three addresses. The compiled RTEMS cache/prefetch register checks passed, and the linked RTEMS kernel had zero condition-code scanner hits. Scanning the native runner and separately linked engine also classified embedded binary data and lookup tables as instructions; all hits were under the engine blob or data symbols.

[Frame comparisons](evidence/replay.json) · [Kernel register tests](evidence/kernel-registers.txt) · [Build recipe](rebuild/README.md) · [File checksums](SHA256SUMS)
