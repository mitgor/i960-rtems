# What the manuals say about memory access on the AcceleRAID 160

Date: 2026-11-29. Offline study. No card was accessed. This document reads Intel's
manuals and the card's stock boot block to explain why an uncached memory access is slow
on this card and what software can change.

Three kinds of statement appear below and are marked:

- **Manual:** quoted or paraphrased from an Intel manual, with section.
- **Firmware:** read from the disassembled stock boot block or runtime (static analysis).
- **Inferred:** my conclusion from the two. These need a card read to confirm.

Sources:

| Document | Used for |
| --- | --- |
| i960 RM/RN I/O Processor Developer's Manual, 273158-001 | Bus interface unit (section 12.4), memory controller (chapter 13). The 80960RS datasheet names this manual as its reference. |
| i960 Jx Microprocessor Developer's Manual, 272483-002 | Data cache, instruction cache, on-chip data RAM (chapter 4). The RS core is a JT. |
| 80960RS datasheet, 273328 | Confirms a 100 MHz JT core, a 66 MHz internal bus, and that the bus interface unit "implements prefetching and write merging". |
| RM/RN/RS specification update 273164-003, initialization guide 273166 | Checked for errata on write merging, ECC and the bus interface. None found. |

## 1. Summary

1. **An uncached access crosses three stages.** Core (100 MHz, 32-bit) → bus interface
   unit → internal bus (66 MHz, PCI-like) → memory controller → SDRAM (66 MHz). The card
   measures about 35 core cycles per uncached word load. The SDRAM part of that is about
   6 SDRAM clocks (9 core cycles) in the manual's waveform; the rest is the two crossings.
2. **There are no SDRAM timing registers.** The SDRAM control register only holds
   drive strengths and a read-only bus-width bit. Software cannot shorten the access.
3. **ECC is on, and it makes narrow writes expensive.** The boot block writes 14 to the
   ECC control register for this board type. With ECC on, any write narrower than the
   SDRAM data bus becomes a read-modify-write.
4. **The memory controller keeps only one SDRAM row open per "leaf".** An access to a
   different row of the same leaf pays a precharge and row activation, 6 more SDRAM clocks
   in the manual. The cost model used so far ignores this. In the interpreter, about 40%
   of all bus accesses in a Doom frame change row.
5. **The data cache rules are now known from the manual, not guessed.** A single load
   fetches and validates one word. `ldl`/`ldq` validate every word they read. A word
   store that misses takes over the cache line; a byte or 16-bit store never does.
6. **Two control bits are worth reading on the card:** instruction prefetch and write
   merging in the bus-interface control register. The boot block turns prefetch off; one
   runtime routine turns it on, and I could not show that it runs.

What this changes for the optimisation work is in section 7. What to read and measure on
the card is in section 8.

## 2. The data cache (Jx manual, chapter 4)

All **Manual**:

- 4 KB, direct mapped, 16-byte lines, one valid bit per word (4.5).
- "Natural" fill: on a miss the processor fetches only what the load asked for. Byte and
  16-bit loads are promoted to a word (4.5.3). So a single load validates one word. The
  earlier cost model assumed this from timing; the manual confirms it.
- "When any words accessed by a `ldl`, `ldt`, or `ldq` instruction miss the data cache,
  every word accessed by that load instruction is updated in the cache" (4.5.2). A
  naturally aligned multi-word load reloads all its words in one bus transaction.
  **So one `ldq` validates a whole 16-byte line.** This settles the open question behind
  the column-prefetch prototype.
- Write-through and write-allocate (4.5.4). A word or multi-word store that misses
  allocates the line: the tag changes, the stored words become valid and the other valid
  bits are cleared. So a word store to a new place evicts whatever line was there.
- A byte or 16-bit store never changes tags or valid bits. It updates the cached word
  only if that word is already valid.
- Instruction cache: 16 KB, two-way, 16-byte lines, valid bit per word. A miss fetches
  four words when the instruction pointer is in the first half of a line, otherwise two
  (4.4).
- On-chip data RAM `0x000–0x3ff`: no bus activity, never cached, data only (4.1).

The interpreter now has these rules as `--jx`. With them the baseline frame has 45,066
read misses (46,495 with the earlier approximation), so earlier conclusions stand.

## 3. The bus interface unit (273158, section 12.4)

All **Manual** unless marked:

- It is the only device on the core's bus and connects it to the 64-bit, 66 MHz internal
  bus. "All data moving through the BIU is buffered."
- Write buffer: two entries, each one address and up to 16 bytes. Read buffer: one
  entry, 16 bytes. Accesses are processed in order, except that instruction fetches may
  pass waiting writes.
- **Write merging.** Two word stores are merged into one internal-bus access when the
  first is at an address that is a multiple of 8, the second is at that address plus 4,
  and the first has not yet started on the internal bus. Nothing else is merged; byte
  stores are never combined.
- **Instruction prefetch.** Each instruction fetch is extended by 16 bytes, kept in a
  prefetch buffer. If the next fetch starts exactly there, no bus access is needed.
- Both are controlled by the BIU control register at `0x1640`: bit 1 write merging,
  bit 0 instruction prefetch. Reset value 3 (both on).
- **Firmware:** the boot block writes 2 to `0x1640` (`feffd150`): merging on, prefetch
  off. The runtime has a routine at `c0051160` that writes 3. I found no direct call or
  pointer to it, so the card's present value is unknown.

## 4. The memory controller (273158, chapter 13)

### 4.1 SDRAM rows ("pages")

**Manual** (13.3, 13.3.4, 13.3.6):

- SDRAM runs at 66 MHz with burst length four.
- The controller treats memory as pages of 2 KB with a 64-bit data bus and 1 KB with a
  32-bit data bus. A page is one SDRAM row.
- It keeps one page open per leaf. With 64 Mbit parts there are four leaves per bank.
- A read that hits an open page: address decode, column address, CAS latency, ECC check,
  then data. In Figure 13-10 the first data arrives about 5 clocks after the start.
- A read that misses: precharge, wait Trp (3 clocks), row activate, wait Trcd (2 clocks),
  then as a hit. Figure 13-11 shows 6 more clocks.
- Writes follow the same hit and miss rule.
- A refresh closes every page.

### 4.2 ECC

**Manual** (13.3.7, 13.6.6):

- ECC control register `0x1534`: bit 3 ECC on, bit 2 correct single-bit errors, bit 1
  report multi-bit errors, bit 0 report single-bit errors.
- "If the internal bus master writes less than the data bus width programmed in the SDCR
  and ECC is enabled in the ECCR, then the MCU translates the write transaction into a
  read-modify-write transaction." The internal-bus transaction completes first, but the
  controller stays busy and later transactions are retried until it finishes (13.3.7.2).
- "If ECC is not enabled, the above read-modify-write flow is not required for a partial
  write. The MCU writes the partial data without penalty."
- On reads with ECC on, the controller checks the code before driving data.

### 4.3 What cannot be changed

**Manual** (13.6.2, 13.3.3): the SDRAM control register `0x1504` has five drive-strength
bits and a read-only bus-width bit (bit 2, sampled from a pin at reset). There are no
fields for CAS latency, Trp or Trcd. "The MCU does not support switching between 32-bit
mode and 64-bit mode."

## 5. What the stock boot block programs

**Firmware** (boot block, `feffcf30–feffd4f0`):

- It reads a board selector from byte `0xe0400000`, low five bits.
- For selectors 8 and 9 it reads a memory module's SPD data into on-chip RAM at `0x60`
  and turns ECC on only if SPD byte 11 says the module has ECC.
- For selector 11 it uses fixed settings:

| Register | Value written | Meaning |
| --- | --- | --- |
| SDRAM base `0x1508` | `0xc0000000` | Memory starts at `c0000000`. |
| SDRAM control `0x1504` | `4` | Low drive strengths. Bit 2 is read-only. |
| Boundaries `0x150c`, `0x1510` | `0x80000004` (or `0x80000008` if bit 0 of `0xe0200000` is set) | 64 Mbit parts; one bank ending at 16 MiB (or 32 MiB). |
| ECC control `0x1534` | `14` | ECC on, single-bit correction on, multi-bit reporting on. |
| BIU control `0x1640` | `2` | Write merging on, instruction prefetch off. |

- The repository's emulator notes record selector 11 for this card "from a post-boot
  observation" (`docs/hardware/ACCELE160-EMULATOR-ASSUMPTIONS.md`).

**Inferred:**

- **ECC is on.** Selector 11 sets it unconditionally, and Linux documents the card as
  "16MB ECC SDRAM".
- **The data bus is 32 bits wide.** One bank of 16 MiB built from 64 Mbit parts is not a
  64-bit configuration in the manual's table (the smallest is 32 MiB). Two 4M×16 parts
  give 16 MiB at 32 bits. If so, a page is 1 KiB and there are four leaves of 4 MiB:
  `c0000000`, `c0400000`, `c0800000`, `c0c00000`.
- Then word stores are full-width and cost no read-modify-write, while **every byte and
  16-bit store is a read-modify-write.**
- If the bus were 64 bits wide instead, single word stores would also be
  read-modify-writes unless merged in aligned pairs. One read of `0x1504` bit 2 decides.

## 6. What this means for a Doom frame

The interpreter now counts bus transactions and row changes (`--sdram`), with 1 KiB rows
and one open row per leaf ([`results/sdram-pages.json`](results/sdram-pages.json)).
Per frame, 168-frame walk, pinned WAD:

| | Baseline (v1) | All prototypes with four-word copy (v40) |
| --- | ---: | ---: |
| Bus reads (data cache misses) | 45,066 | 40,829 |
| Bus writes (every store) | 94,209 | 44,455 |
| Instruction fetches (cache misses) | 6,562 | 3,172 |
| Byte and 16-bit stores (read-modify-write if section 5 is right) | 56,061 | 18,520 |

Row changes per frame depend on where things are placed:

| Placement | Baseline | v40 |
| --- | ---: | ---: |
| Everything in one leaf | 81,057 | 61,719 |
| Card-like packing (image at `c0810000`, allocations after it, 4 MiB leaves) | 58,084 | 48,474 |
| Screen buffer and frame slots in their own leaf, the rest in one | 62,612 | 45,189 |
| Four leaves: code, static data and stack, heap, screen | 57,568 | 41,096 |

- **Roughly 40% of all bus accesses change row**, in every placement.
- At the manual's 6 SDRAM clocks (9 core cycles) each, 58,000 row changes are about
  5 ms of a frame the model puts at 40–50 ms. The card has not measured this cost.
- **Placement matters less than expected.** The packing the card probably has is already
  close to the four-leaf ideal, because the 6 MiB zone straddles the leaf boundary at
  `c0c00000` and the screen buffer lands in the upper leaf. The worst case, everything in
  one leaf, would cost about 23,000 more row changes per frame. The card-like packing is
  my reconstruction from `ARENA_BASE` and the allocation order, not a measurement.
- The reconstruction can be checked by logging three pointers on the card: the engine
  base, the zone base and `I_VideoBuffer`.

Two earlier observations fit this picture:

- The card's 64 KiB word copy (`cache_bench` case 5) costs about 9 cycles more per word
  than a separate read plus a separate write. Its source and destination are 64 KiB
  apart in one allocation, so every access changes row.
- The card's two screen copies show no such penalty. In the reconstruction their source
  and destination are in different leaves.

One earlier inference is weakened: `cache_bench` case 4 (320-byte stride) was used to
argue that strided and sequential reads cost the same. Case 4 also contains a multiply,
so its extra 3.6 cycles per load could be the multiply, a row change every third load, or
both.

### 6.1 The RTEMS kernel region is outside the data cache

**Firmware and repository** (`rtems/accele160/doom_dma/link.ld`, `app.c`):

- The kernel image is linked at `c0710000`, its interrupt stacks at `c0724000`, and
  the RTEMS workspace, which holds every task stack, at `c0730000–c075ffff`.
- The stock cache templates cover `c0000000–c05fffff`. In exclusive Doom mode the
  second template is moved to `c0800000–c0ffffff`. Neither covers `c0710000–c078ffff`.
- So kernel data, the interrupt stack and all task stacks are never data-cached. The
  Doom engine runs on an RTEMS task stack, so **its stack is uncached too**. The
  interpreter runs so far treated the stack as cached.

Counting stack traffic in the interpreter (`--pin-stack`,
[`results/sdram-pages.json`](results/sdram-pages.json), key `stack`): the baseline does
5,467 stack loads and 5,052 stack stores per frame; the all-prototype build does 10,316
and 2,686. At 35 cycles instead of 8 per load that is about 1.5 ms per frame for the
baseline and 2.8 ms for the all-prototype build, which passes more arguments on the
stack. Giving the engine a stack inside the cached arena would recover this.

## 7. What software can do, in order of confidence

| Option | Basis | Expected effect | Risk |
| --- | --- | --- | --- |
| Prefer word stores to byte and 16-bit stores | Manual, plus section 5 | Each avoided narrow store saves a read-modify-write. The span alignment and visplane alignment prototypes already do this; the paired column store halves the count but each 16-bit store is still a read-modify-write. | None beyond the prototypes' own. |
| A two-column wall kernel that writes four pixels as one word | Same | Would remove most of the remaining 18,520 narrow stores. Not prototyped: two adjacent columns have different vertical ranges. | Code complexity only. |
| `ldq` prefetch of sequentially read data | Jx manual 4.5.2 | Column prefetch: 3,300 fewer read misses per frame, modelled +0.7 ms. Now supported by the manual, no longer conditional. | None; reads stay inside lines that hold used bytes. |
| Four-word screen copy | Jx manual, card's two-word result | 3.0 → about 1.6 ms. | Needs 16-byte aligned buffers. |
| Turn instruction prefetch on (`0x1640` bit 0) if the card has it off | 273158 12.4.4.3, boot block | Fewer bus fetches for straight-line code on instruction-cache misses (3,000–6,500 per frame). | A plain control bit with reset value on. Restore on exit. |
| Keep stores in aligned pairs so they merge | 273158 12.4.4.4 | Two word stores become one bus access. `stl` to an 8-byte aligned address has the same effect. | None. |
| Turn ECC off during exclusive Doom (`0x1534` = 0) | 273158 13.3.7.5 | Removes the read-modify-write from all narrow stores and the check from reads. | **High.** Memory written with ECC off has stale check bytes. If ECC is turned on again without rewriting that memory, reads fault. Exclusive Doom is reset-only and the boot block re-initialises memory, but this must be proven on a spare, with the stock flash audit, before use. Not recommended before the cheaper options are measured. |
| Run the Doom engine on a stack inside the cached arena | Section 6.1 | About 1.5–2.8 ms per frame by the model. | Low: the project already switches to owned stacks elsewhere. |
| Data-cache the kernel region in exclusive mode (repoint the first template, which then covers only parked firmware) | Section 6.1; same mechanism as the accepted private cache map | Faster kernel, interrupt and network paths. | Medium: host-written control and staging pages in that region must stay uncached or be invalidated, as for the WAD pages today. |
| Place hot buffers in different leaves | 273158 13.3.4 | Small under the reconstructed layout; avoids up to 23,000 row changes if the real layout is worse. | None. |

Not possible: shortening SDRAM timing, changing the bus width, enlarging the caches.

## 8. Card reads and measurements this study asks for

All read-only. They are wired into the calibration recorder
(`PLAT_DEFS="-DDOOM_CALIB2 -DC2_READ_ECC_CONTROL"`, see README section 9):

| Read | Answers |
| --- | --- |
| `0x1534` ECC control | Is ECC on (expected `0xe`)? |
| `0x1504` SDRAM control, bit 2 | 32-bit or 64-bit data bus, so 1 KiB or 2 KiB rows and whether word stores are full-width. |
| `0x150c`, `0x1510` boundaries | Part type and bank sizes (expected `0x80000004` twice). |
| `0x1640` BIU control | Are write merging and instruction prefetch on? |

The manual lists all five as plain read/write registers; none is read-clear.
`tools/calib2_decode.py` prints them decoded.

| Calibration cases | Answers |
| --- | --- |
| 22–25 | Word against byte, 16-bit and two-word stores: the read-modify-write cost. |
| 26–28 | Confirms that `ldq` and `ldl` validate all their words (the manual says they do). |
| 29, 30 | Four-word against one-word copy. |
| 31, 32, 33 | Cost of an SDRAM row change for loads and stores, with two streams and with one strided stream. |

The set now has 34 cases. It ran end to end in the interpreter inside the platform image
built by the project's own AcceleRAID builder: 36 frames, every record valid, registers
decoded.

## 9. Other register facts now checked in 273158

The research report listed the bridge's EBCR bit table as wanted. From Table 14-47
(PCI configuration offset `40h`, internal address `0x1040`), all **Manual**:

| Bit | Meaning | Default |
| --- | --- | --- |
| 9 | Secondary PCI bus: set means 32-bit only. | From `S_REQ64#` at reset. |
| 8 | Primary PCI bus: set means 32-bit only. | From `P_REQ64#` at reset. |
| 6 | Secondary dual-address-cycle medium decode enable. | 0 |
| 5 | Reset internal bus (also resets the core); cleared by hardware. | 0 |
| 3 | Upstream prefetchable memory enable. | 1 |
| 2 | **Configuration cycle retry.** Set: the primary interface answers every configuration cycle with Retry. | From the `RETRY` pin at reset. |
| 1 | Core processor reset; software can only clear it. | From `RST_MODE#` at reset. |
| 0 | Posting disable. | 0 |

- This confirms, from the RM/RN manual itself, the bit the EBCR-release experiment
  relies on (bit 2). Earlier notes took it from the 80303 manual.
- The stock value `0x48` is bits 6 and 3. On a 32-bit card bits 8 and 9 may read as set,
  so a `setpci` read of offset `40.w` could show `0348` rather than `0048`. Compare bits
  0–7 only.
- The manual's device IDs are `0962`/`0964` (bridge) and `1962`/`1964` (address
  translation unit) for the RM and RN. It does not list the RS value `2962`.

## 10. Limits

- Nothing here was measured on a card.
- The 32-bit data bus and the 4 MiB leaves are inferred from the part type and bank size
  the boot block programs. A read of `0x1504` settles it.
- The board selector value 11 comes from the repository's notes, not from this study.
- The manual is for the RM and RN. The RS datasheet points to it, and the stock firmware
  uses its register layout, but an RS-specific difference in the memory controller cannot
  be excluded.
- Clock counts are read from the manual's waveforms. They describe the SDRAM side only.
  How many core cycles the bus interface unit adds is not stated anywhere I found.
- The interpreter's row model ignores refresh, which closes all rows about every 15 µs
  of bus time, so real row changes are somewhat higher.
