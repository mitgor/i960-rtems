# i960 processor identity per card

This page is the single reference for which Intel i960 I/O processor each card uses,
and for where register facts were taken from. Card admission gates live in
[`card_profiles/`](../../card_profiles/README.md). Each profile now carries a `processor`
record matching this table.

| Card profile | Processor | Core | Register reference | Errata | Identity evidence |
| --- | --- | --- | --- | --- | --- |
| `dac960pg` | Intel 80960RP | 80960JF-class Jx core, 33 MHz | i960 Rx Developer's Manual 272736-002 | RP/RD spec update 272918 | Bridge `8086:0960`. |
| `accele160` | **Intel 80960RS (GC80960RS100)** | 80960JT, 100 MHz | **i960 RM/RN Developer's Manual 273158** (the RS datasheet points here) | **RM/RN/RS spec update 273164** | See below. |

## AcceleRAID 160: 80960RS, not 80303

Repository documents written before 2026-11-29 call this card an "80303". That is
wrong. The 80303 is a related part, and its manuals were used as the register
reference because the two chips share most of the register layout.

The evidence that it is an 80960RS:

1. **Package marking.** The user reports a photo of the board showing the processor
   marked **960RS100**. The photo is not archived here and has not been independently
   reviewed in this research branch.
2. **PCI identity.** The bridge function `37:09.0` reads `8086:2962`. pci.ids lists the
   80303 bridge as `8086:0309`, and `2962` is not listed at all.
3. **Vendor documentation.** Linux README.DAC960 and the Broadcom/LSI AcceleRAID
   160/170LP guides list a "100MHz Intel i960RS".
4. **Stock firmware 6.00-05.** The runtime decodes SBR1 (`0x1510`) as a 6-bit field at
   bits 5:0 in 4 MiB units, which is the RM/RN/RS format; the 80303 uses a 5-bit field at
   shifted positions. The boot block's board-11 path also configures 16 MiB, which is
   below the 80303's 32 MiB minimum.

Full reasoning, links and offline tools:
[research report](../research/I960-RESEARCH-20261129.md),
[firmware evidence](../research/i960-cpu-type-tools/CPU-TYPE-EVIDENCE.md).

## Register provenance for the AcceleRAID 160

Status key:

- **Cross-checked:** the same address or bit appears in an independent reference for
  this family. The references used are the RP header shipped in the repo's
  `rtems-4.6.6` tarball (`libcpu/i960/include/i960RP.h`, which covers the
  ancestor of the RM/RN/RS), a live register read, or the JT core manuals.
- **80303-only:** the fact was taken only from the 80303 manuals. It must be rechecked
  against 273158 or 273164 before anyone relies on it.

| Fact used in the repo | Taken from | Status |
| --- | --- | --- |
| Local MMR block `0x1000–0x1FFF`; EBCR at `0x1040` and bridge PCI offset `0x40` | 80303 273353 table 14-46 | Cross-checked (`EBCR_ADDR 0x1040` in `i960RP.h`). |
| EBCR bit 2 = Configuration Cycle Retry; mode 3 retries until the core clears it | 80303 273395 / 273353 / 273358 | Cross-checked (`EBCR_CCR_MASK 0x4` in `i960RP.h`; RM datasheet and IQ80960RM manual describe the same RESET MODE/RETRY behaviour). |
| EBCR bit 0 posting disable, bit 1 core reset, bit 3 upstream prefetchable enable, **bit 5 reset internal bus, bit 6 secondary DAC medium decode** | 80303 273353 table 14-46 | **80303-only.** Stock writes EBCR = `0x48`, `0x08`, `0x20` and `0x14`; recheck each bit against 273158. |
| ATU: PIABAR/PIALR/PIATVR at PCI `0x10/0x40/0x44`; BAR upper 4 KiB maps `PIATVR + 0x1000`; first 4 KiB is the MU | 80303 273353 §15.2.1.1, §15.7 | Cross-checked by live reads (`docs/hardware/accele160-startup.md`) and `i960RP.h` (`0x1210/0x1240/0x1244`). |
| Messaging unit at `0x1310…` (IMR, OMR, IDR at `0x1320`, IISR, IIMR) | 80303 manual | Cross-checked (`i960RP.h`); 273396 says the 80303 MU is unchanged from RM/RN. |
| Three DMA channels at local `0x1400/0x1440/0x1480` | 80303 manual | Cross-checked (`i960RP.h`; the RS datasheet lists 3 channels). **The DMA bit semantics are 80303-only.** |
| Memory controller SDCR `0x1504`, SBR0/1 `0x150c/0x1510` | Stock firmware | RM/RN/RS format (firmware decode). The repo's emulator memory model is **80303-only and should be rechecked.** |
| Internal bus and SDRAM speed | 80303 (100 MHz) assumptions | **Likely wrong for this card.** The RS/RM/RN internal bus is 66 MHz with up to 528 MB/s SDRAM. |
| Jx core MMRs (`0xff008xxx`), timers (`0xff0003xx`), caches, no snooping of external writes, `sysctl`/software-interrupt behaviour | 80303 §4.3.5/§4.4.6 and the Jx manuals | Core property, shared by every JT-core part. Cross-checked against `i960JX_RP_common.h` and the Jx manual. |
| Errata | 80303 spec update 273355 | **Wrong document.** Use 273164 (RM/RN/RS). |

Additional firmware observations (2026-11-29, offline):

- Stock firmware uses the application-accelerator registers at local `0x1800`, `0x1804`
  and `0x180c`, so this 80960RS has an accelerator unit in use by stock.
- Stock writes EBCR at runtime `c004e8f4` and `c0052df4` and in the boot block at
  `feff0200` and `feff0628`.

## Adding other processors later (80303, 80960RM/RN, ...)

Future card profiles may cover other members of the family, including real 80303 cards.
For each new profile:

- Record the processor in the profile's `processor` block.
- Back the identity with at least the package marking or DEVICEID (`0xFF008710`), plus
  the bridge PCI ID.
- Name its own developer's manual and specification update.
- Treat register facts from a different processor as unverified until the profile's own
  manual is checked. The 80303 documents (273353, 273355, 273395, 273396, 273308) remain
  the correct references for a genuine 80303 profile.
