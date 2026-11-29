# RC1 card-side frame staging

The released native Doom II runner spends **327,779 guest instructions** copying and checksumming one 65,536-byte presentation slot. **262,144 instructions (80.0%)** are attributable to FNV-1a once the frame is already being copied. This includes 65,536 serial multiplies. It is an instruction share; physical time also depends on memory traffic and instruction scheduling.

| Emulator experiment | Instructions/frame | Word reads | Word writes | Illustrative ms/frame at 100 MHz |
| --- | ---: | ---: | ---: | ---: |
| Published RC1 combined loop | 327,779 | 16,384 | 16,384 | 10.00–11.96 |
| Copy alone, same loop structure | 65,635 | 16,384 | 16,384 | 7.37 |
| Hash alone, same loop structure | 311,378 | 16,384 | 0 | 8.85–10.81 |

The standalone costs share 49,234 instructions for setup, frame loads and iteration. Adding both would count that work twice. The marginal checksum costs **2.62–4.59 modeled ms/frame** under the assumptions below. The previous card receipt’s 9.92 ms host capture begins after publication and measures a different interval.

## What ran

The harness verifies the SHA-256 of the released RC1 RAM1 payload. It executes the original bytes at runner offsets 0x7bc through 0x83f in the i960 interpreter, using a low alias for instruction fetch and the original board data addresses. The measured interval starts with the source/destination setup and ends at the branch immediately before the first publication fence. The function’s checks, frame generation store, FNV seed initialization, publication fences, host readback and ACK wait are outside the interval. The controls are in-memory reductions of those same instructions: they omit the hash operations or the destination operations and adjust the two loop back edges. They are measurement controls only.

Each mode ran against a zero frame, an address-dependent pattern and complete Doom II slots from RC1 replay frames 167 and 168. Every read and write was checked for the expected sequential address within each page. All sixteen staged pages matched the source, all intervening gaps kept their sentinel bytes, and the full-slot checksum matched an independent bytewise FNV implementation. The hash-only control performed zero stores. The combined loop's instruction counts were identical on all four inputs. [Measured counts and frame identities](results/rc1-frame-stage.json) · [Emulator harness](tools/frame_stage_cost.py)

## Timing assumptions

The interpreter measures guest instructions and access counts. For scale, the table prices a sequential word store at seven cycles, each source load at 35 cycles, a conditional branch at two cycles and other instructions at one. The second estimate charges three additional cycles per multiply. These are sensitivity cases with a cold, word-valid source and sequential stores within each 4 KiB page. They do not establish physical upper or lower bounds. The interpreter uses checked memory callbacks for this experiment; no PCI or SDRAM wait states, load/store queue overlap, warm source data or instruction-cache effects were measured. [Earlier calibration, section 4](README.md) · [RC1 hardware comparison procedure](../../../artifacts/current/accele160-doom-v43-rc1/README.md)

## Reproduction and next comparison

From the repository root, run the harness with Python 3 or PyPy 3. Its default inputs are deterministic. An optional frame must contain the entire 65,536-byte slot, including the trailer. To reproduce the recorded Doom II inputs, run the existing RC1 168-frame native replay with keys.txt and the 4 KiB WAD limit. In the profiler’s flat link the symbol _doom_platform_frames is at 0x1ad880. Add `--dump-range 0x1ad880:131072:slots.bin` and split the dump into its two 65,536-byte slots. The first 64,000 bytes of each matched the replay pixel digest for frames 167 and 168 respectively.

```sh
python3 docs/research/i960-doom-offline-profiler/tools/frame_stage_cost.py
```

The first optimization worth testing is to hoist the FNV prime and byte mask out of the inner loop. RC1 loads both constants on every word, costing 32,768 instructions per frame. Loading each once instead would save 32,766 instructions if the compiler keeps both in registers without spills. Verify disassembly, staged bytes, checksums and register pressure before timing it. Keep the original RC1 binary for the first real-card run.

The [constant-hoisting experiment](../../../artifacts/experiments/accele160-frame-fnv-hoist/README.md) measured the predicted 32,766-instruction saving with exact frame and checksum matches.
