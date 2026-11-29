# First stock ring request: current execution boundary

## Observed in the bounded 20M run

The paired [receipt](../accele160-first-ring-window-pair-20261116/receipt.json) records stock slot word 0 changing from `0x50200001` to zero after IDB bit 4. The first status entry remains eight zero bytes, the 1004-byte output SHA-256 remains `fa16c3b03c75c0d2a74b01ab8bd3806b53f82abc36bbcc29ae987898f56f5544`, and the guest receives no completion. These are observations of the configured model windows, not a claim about physical card behavior.

The [20M emulator log](../accele160-stock-ring-window-20m-20261116/emu.log) records a write of `0xc0611320` to MU DMA1 descriptor register `0x1450`, then `1` to control register `0x1440` at the first post-doorbell step. No `mu-dma1-host-copy` checkpoint follows. For each subsequent million modeled instructions, the delay caller at `0xc004f71c` appears roughly 10,309 times. Sampled IPs cluster at `0xc00505f0..0xc0050608` and `0xc004f718..0xc004f760`; no processor fault is reported. Earlier legacy mailbox requests *did* record DMA1 host copies from the same descriptor address, so the descriptor address alone does not identify the new transfer.

## Static path and immediate missing condition

The installed stock runtime [disassembly](../accele160-timer-interrupt-20261025/stock-runtime-c004d000.dis) at `0xc004f670..c004f6e8` constructs a DMA1 descriptor at the pointer held in `c0494a20`, stores it at `0x1450`, and starts channel 1 through `0x1440`. Descriptor words are `[0, host-low, host-high, local-source, length, flags|0x30]` from incoming `g0,g4,g1,g2,g3`; the wrapper passes `g3=0x0f`, yielding `0x3f`. The wrapper at `0xc004fc20..c004fca0` first copies local source bytes into the staging buffer `c0610320` and then invokes this transfer routine. This is a **local-to-host** transfer, not the ring slot intake; the latter is direct CPU `ld` and 64-byte `ldq/stq` copying at `0xc004fa50..c004fa88`.

After starting DMA1, `0xc004f718..c004f760` polls status register `0x1444` and calls delay routine `0xc00534a0`. The model's [NativeCore.cc](../../../rtems/accele160/emulator/third_party/sim5/src/NativeCore.cc) synthesizes DMA1 end-of-chain only when `hostDmaOutput.valid` is true and the descriptor exactly matches that configured output. `submitInboundMailboxPayload` resets this object and supports only IOCTLs `0x01`, `0x2d`, `0x11`, `0xd0`, `0x15`; the `0x8e` memory mailbox setup sets no valid output. This is a sufficient model-side explanation for the missing DMA1 completion. The actual descriptor words, host destination and length were **not** saved in the run. Therefore the transfer's role in the first GET_CTLR_INFO lifecycle remains unproven, as does any ISP dependency.

The scanner calls `0xc004fd50`, which installs the memory mailbox completion callback at copied command object `+0x98`, and then branches to `0xc004e380`. That function can enqueue a tag from object `+0x50` into the work queue at `c03e2740/2748`; the worker at `0xc004d070` can dequeue it and call a tag-specific function. No saved snapshot proves the queue increment, dequeue, or callback execution for this command. A cleared slot is not completion evidence.

## Exact next discriminator

At the first step after posting IDB bit 4, before advancing another million instructions, request these read-only model probes:

```text
I 1440
I 1444
I 1450
R c0611320 4 0
R c0611324 4 0
R c0611328 4 0
R c061132c 4 0
R c0611330 4 0
R c0611334 4 0
R c0400e70 4 0
R c03e2740 4 0
R c03e2744 4 0
R c03e2748 4 0
```

Decode descriptor words 1/2 as the 64-bit host destination, word 3 as local source, word 4 as length, and word 5 as flags. Compare host destination and length to the staged 1004-byte output window and other setup buffers. Capture local source prefix and queue values at the same step. Only then model the observed DMA1 transfer and its completion bit. Re-run a bounded window and check whether status/output change and whether the worker/callback executes. A missing ISP response becomes a candidate only if execution passes this MU DMA1 wait.
