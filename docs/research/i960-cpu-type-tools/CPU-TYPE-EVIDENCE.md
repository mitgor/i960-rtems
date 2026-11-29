# Stock-firmware evidence on AcceleRAID 160 CPU type (offline, 2026-11-29)

**Confirmed:** the board photo shows the CPU package marked **960RS100** (Intel GC80960RS100). The firmware findings below agree with that marking.

Input: artifacts/current/accele160-guarded-20261016/rawflash-{0,1}/data.bin,
SHA-256 0a951782a7ccd1855746ffeb3a1b64563287bc56e0dce77d63b79c71ec3b502a.
This is the accepted stock flash. The runtime was unpacked with the repo's verify_full_dump.unpack:
685,996 bytes at 0xc0010000, entry 0xc004cf70.

Tools, all in this directory:
- unpack_rt.py: unpacks the runtime, loader and boot block.
- memscan.py: finds MEMB absolute-displacement accesses.
- dis.py: a minimal i960 disassembler.

## Findings
1. Runtime c0054388: `ld 0x1510,r4; and r4,0x3f; shlo 22` gives MEM_SIZE.
   The firmware therefore decodes SBR1 as a 6-bit boundary field in bits 5:0 with
   4 MiB granularity. That is the RM/RN/RS layout. Intel 273396 says the 80303's
   "SBR0 and SBR1 boundary now defined by 5 bits and bit locations have been shifted".
2. Boot block feffd3fc..feffd45c, the path taken only when the board selector
   (0xe0400000 & 31) equals 11:
   - It writes SDCR(0x1504)=0x00000004.
   - It writes SBR0(0x150c)=SBR1(0x1510)=0x80000004 (16 MiB, flag bit 24), or 0x80000008
     (32 MiB, flag bit 25) when bit 0 of 0xe0200000 is set.
   - On the 80303, SDCR.2 is reserved (no 32-bit SDRAM) and the memory controller supports
     only 32-512 MiB of 64-bit SDRAM, so a 16 MiB configuration is below the 80303 range.
   - RM/RN range: 8-128 MiB (64-bit), plus a 32-bit mode up to 64 MiB selected by 32BITMEM_EN#/SDCR.2.
3. The size flag word at data-RAM 0x4c uses bits 24..27, which is 16/32/64/128 MiB.
   That matches the RM/RN 8-128 MiB range.
4. No image reads DEVICEID 0xff008710. The reset code overwrites g0 (which holds the
   device ID at reset) at feffc010, so the firmware never identifies the CPU itself.
5. The flash's BIOS region names AcceleRAID 160/170/352 and eXtremeRAID 2000/3000.
   Linux README.DAC960 lists 160=i960RS, 170=i960RM and 352=i960RN.

## Limits
- Register semantics come from search snippets of Intel 273396, the 80303 spec update
  273355 and the 80960RM/RS datasheets, not from full manuals.
- SDCR bit 2 is also set on the SPD (DIMM) paths (0x94 / 0xfc), so bit 2 alone is not proof of 32-bit mode.

## Live confirmation (read-only)
Read 0x1504, 0x150c and 0x1510 from owned code. Expected values for an RM/RN/RS-format
16 MiB board:
- SBR0=SBR1=0x80000004
- SDCR bit 2 set
Also read DEVICEID 0xff008710.
