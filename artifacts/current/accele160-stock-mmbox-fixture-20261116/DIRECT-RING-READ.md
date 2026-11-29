# First stock command-ring read: direct CPU copy, no DMA0 descriptor

This is a static analysis of the **installed** stock runtime in [`stock-runtime-c004d000.dis`](../accele160-timer-interrupt-20261025/stock-runtime-c004d000.dis) combined with the saved [IDB bit-4 replay](../accele160-mmbox-idb10-investigation-20261116/README.md). It identifies the first 64-byte host command-ring fetch. The later 1004-byte output path is not established.

| Address | Installed stock operation | Consequence |
| --- | --- | --- |
| `c004e900..c004e910` | Test inbound doorbell bit 4 and branch via mailbox object `+0x50`. | After `0x8e`, the callback is `c004fa50`. |
| `c004fa50..c004fa5c` | Load mailbox object from `c03e5bd0`, load object `+0x0c` into `r4`, then `ld (r4),g0`. | The first read is a **CPU load** from the command-ring address; in the saved guest `r4 = 0x06340000`. |
| `c004fa60` | Branch to empty-slot path when word 0 is zero. | The unbacked emulator sees zero and stops here; entering the scanner alone is not command consumption. |
| `c004fa6c..c004fa84` | Call `c001c638`, use returned `g0` as destination, set `g1=r4` and `g2=4`, call `c0050480`. | Destination is a stock-allocated command object; its concrete address is **not** in the saved trace. |
| `c0050480..c0050498` | Loop `ldq (g1)` / `stq (g0)`, advance both by 16, repeat four times. | Exactly **64 bytes** are copied from the PCI-visible ring slot into the local command object. |
| `c004fa88..c004fabc` | Store `g14` to source word 0, compute next slot as current `+0x40` with object `+0x14/+0x18` wrap masks, save object `+0x0c`. | The routine writes `g14` over source word 0 and advances the command-ring cursor by 64 bytes. A zero write is likely but must be confirmed in trace. |
| `c004fac8..c004facc` | Pass copied command object to `c004fd50` and common request dispatch. | Later output DMA and status writes are separate work. |

The observed post-`0x8e` object has command-ring base/cursor `+0x0c=0x06340000`, span `+0x00=0x8000`, and `+0x50=c004fa50`. The saved positive trace counted one ring-scanner entry but no actual 64-byte copy or source-word write. It logged no DMA0 register programming after IDB `0x10`. Thus **there is no DMA0 source/destination/length/control descriptor to report for this first slot**. The direct source is `0x06340000`, the copy length is 64 bytes, and the local destination is the runtime return value from `c001c638`, not yet captured.

## Later status-ring store is also a direct CPU store

The installed completion routine `c004ec60..c004ed30` loads object `+0x1c` as the status-ring cursor; in the saved guest that cursor starts at `0x06199000`. At `c004ec88` it writes a 32-bit residual/data word to cursor `+4`, then `c004ec94` writes the packed ID/status word to cursor `+0`. This ordering publishes the nonzero ID **after** the rest of the eight-byte entry, consistent with the saved Linux driver's loop that checks `id > 0`. `c004ed00..c004ed1c` advances the cursor by eight bytes with object `+0x24/+0x28` wrap masks. `c004ed2c` may write outbound doorbell bit `0x2` according to the preceding branch. These are **static instructions**, not an observed completion of the saved Debian `GET_CTLR_INFO` slot. Exact status values and write timing remain unknown.

No corresponding direct copy or DMA register sequence for the first command's **1004-byte output buffer** has been located in this bounded routine. Its source data, PCI transfer mechanism, and completion status require runtime tracing after the model can read the guest ring slot. Do not infer the output bytes from the earlier 512-byte option-ROM reply.

## Minimal next trace

1. In an opt-in model, back **only** the parsed first 64-byte guest ring slot at the same low address seen in the `0x8e` setup and object snapshot. Its exact bytes and SHA-256 are in [the fixture](fixture.json). Do not overwrite the separate 64-byte hardware-mailbox backing.
2. Log `r4` at `c004fa5c`; `g0/g1/g2` at `c0050480` entry; the 64 destination bytes after `c0050498`; `g14` and source word 0 before/after `c004fa88`; and object `+0x0c` before/after `c004fabc`. The expected *instruction path* is precise; destination bytes and address must be observed.
3. Run a no-IDB-bit4 control with the same backed slot. It must not reach the copy or write the source. Also log DMA0 registers `0x1400..0x1420` to confirm they stay unchanged in this stage.
4. Stop before a host status or output completion unless stock firmware actually writes it. The later 1004-byte output and eight-byte status entry need separate PCI/DMA modeling and before/after guest-memory captures specified in [the completion plan](CAPTURE-PLAN.md).

This is an offline emulator observation, not proof of the physical bus mapping or flash readiness.
