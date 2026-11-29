# i960 external sources: repositories, documents and links

Catalogue of everything external found during the 2026-11-28/29 research. Findings and
reasoning are in [I960-RESEARCH-20261129.md](I960-RESEARCH-20261129.md); this file is
only the link list.

The status column records the original research sandbox, before the subsequent local
downloads. See [the local download inventory](I960-DOWNLOAD-INVENTORY-20261129.md)
for current acquisition status and checksums.

## How to read the status column

| Status | Meaning |
| --- | --- |
| **Downloaded** | Fetched and read in the research sandbox; hashes are in the report, §11. |
| **In repo** | Already inside this repository. |
| **Search only** | Seen in search-engine results; the page or PDF itself was not opened, because the sandbox blocked the host. Titles, order numbers and quoted facts come from result snippets. |
| **Not opened** | A GitHub repository outside this session's access. Known only from search results. |
| **Not found** | Searched for, no copy located. |
| **Presumed dead** | Old Intel address; not tested. |

None of the "Search only" links was confirmed to be live. Mirrors are listed where
known, so try the next one if a link fails.

## 1. Source code and repositories

### 1.1 i960 toolchains

| What | Link | Version / notes | Licence | Status |
| --- | --- | --- | --- | --- |
| GCC 3.3.6 (the repo's compiler) | <https://ftp.gnu.org/gnu/gcc/gcc-3.3.6/gcc-core-3.3.6.tar.bz2>; Ubuntu copy <http://old-releases.ubuntu.com/ubuntu/pool/main/g/gcc-3.3/> | Last GCC line with a working i960 port | GPL | Ubuntu copy downloaded |
| GCC 3.4.6 | <http://old-releases.ubuntu.com/ubuntu/pool/main/g/gcc-3.4/> | i960 marked obsolete; same backend bugs | GPL | Downloaded |
| GCC 3.2.3 | <http://old-releases.ubuntu.com/ubuntu/pool/universe/g/gcc-3.2/> | The official RTEMS 4.6 compiler | GPL | Downloaded |
| GCC 2.95.4 | <http://old-releases.ubuntu.com/ubuntu/pool/universe/g/gcc-2.95/> | Same backend bug | GPL | Downloaded |
| binutils 2.27 (the repo's assembler and linker) | <https://ftp.gnu.org/gnu/binutils/binutils-2.27.tar.bz2>; Ubuntu copy <http://old-releases.ubuntu.com/ubuntu/pool/main/b/binutils/> | i960 not yet marked obsolete | GPL | Ubuntu copy downloaded |
| binutils 2.29.1 | same Ubuntu directory | i960 marked obsolete; code functionally identical to 2.27 | GPL | Downloaded |
| DrItanium gcc-i960-11.3.0 | <https://github.com/DrItanium/gcc-i960-11.3.0>; issue on the bbs/bbc condition-code bug <https://github.com/DrItanium/gcc-i960-11.3.0/issues/1> | GCC 11.3 with the 3.4.6 i960 backend grafted in | GPL | Not opened |
| DrItanium binutils-i960-2.38 | <https://github.com/DrItanium/binutils-i960-2.38> | i960-elf from 2.29 grafted into 2.38 | GPL | Not opened |
| nkito i960_sbc | <https://github.com/nkito/i960_sbc> (Docker image `ghcr.io/nkito/i960_sbc:latest`) | binutils 2.21.1, gcc 2.95.3, newlib 1.8.2 for a hobby i960 board | GPL parts | Not opened |
| Intel GNU/960 source tree (CMU mirror) | <https://www.cs.cmu.edu/afs/cs/project/cmcl/OldFiles/link.vcnectar/gnu960/src/>; release notes <https://www.cs.cmu.edu/afs/cs/project/cmcl/OldFiles/link.vcnectar/gnu960/RelNotes50.htm>; tool manuals <https://www.cs.cmu.edu/afs/cs/project/cmcl/link.vcnectar/gnu960/html/tools/start.htm> | Oct 1996: gcc960, gas960, gdb960, gcdm960, gmpf960, gcov960 | GNU parts GPL | Search only |
| biggestsonicfan i960-CTOOLS-with-NINDY | <https://www.github.com/biggestsonicfan/i960-CTOOLS-with-NINDY> | Mirror of CTOOLS 5.0 and NINDY with build notes | Mixed | Not opened |
| RTEMS 4.6 official i960 tool set | <https://ftp.rtems.org/pub/rtems/releases/4.6/tools/>; RPMs <https://ftp.rtems.org/pub/rtems/archive/rpms/linux/4.6/redhat/7.3/i386/>; guide <https://docs.rtems.org/releases/rtems-4.6.0/started-4.6.0.pdf> | binutils 2.13.2.1, gcc 3.2.3, newlib 1.11.0, gdb 5.2 with OAR patches | GPL | Search only |
| RTEMS 4.5 tool versions | <https://docs.rtems.org/releases/4.5.1-pre3/rtemsdoc/html/started/started00034.html> | gcc 2.95.3, binutils 2.10 | GPL | Search only |
| Intel CTOOLS 6.5 source | Old addresses `ftp.intel.com/pub/i960/gnu/6.5_patches` and `developer.intel.com/design/i960/patches/`; mentioned in <https://groups.google.com/g/intel.microprocessors.i960/c/FNlAsMokvHM> | Last Intel compiler, Dec 1998 | Proprietary plus GNU parts | Not found; old addresses presumed dead |
| Archive of ftp.intel.com | <https://archive.org/details/2015-02-03.ftp.intel.com> | Snapshot of 2015-02-03; may hold `/pub/i960` | — | Search only; contents unknown |
| Apple and Google mirrors of old GCC i960 files | <https://opensource.apple.com/source/gcc3/gcc3-1161/gcc/config/i960/i960.h.auto.html>; <https://gnu.googlesource.com/gcc/+/14bc1c0e15633ea781d76d0ae4274b2e27d51db5/gcc/config/i960> | Browsable backend source | GPL | Search only |
| FreeBSD i960-rtems ports (removed) | <https://www.freshports.org/devel/i960-rtems-gcc>; <https://freshports.org/devel/i960-rtems-binutils/> | History only | — | Search only |

### 1.2 RTEMS

| What | Link | Notes | Status |
| --- | --- | --- | --- |
| RTEMS 4.6.6 | <https://ftp.rtems.org/pub/rtems/releases/4.6/4.6.6/>; in repo at `artifacts/rtems-20261011/sources/rtems-4.6.6.tar.bz2` | Contains the i960RP BSP `rxgen960`, `cvme961`, `i960sim`, and `libcpu/i960/include/i960RP.h` and `i960JX_RP_common.h` | In repo |
| newlib 1.11.0 with RTEMS diff | in repo at `artifacts/rtems-20261011/sources/` | Used for headers in the compiler experiment | In repo |
| RTEMS git history of the i960 port | <https://git.rtems.org/rtems/log/cpukit/score/cpu/i960/cpu.c?showmsg=1>; <https://git.rtems.org/rtems/log/c/src/lib/libbsp/i960/rxgen960/configure.in?showmsg=1> | Removal history | Search only |
| RTEMS i960 Applications Supplement | <https://docs.rtems.org/docs/4.6.0pre5/share/rtems/pdf/i960.pdf>; <https://docs.rtems.org/docs/4.5.1-pre3/rtemsdoc/pdf/i960.pdf> | Covers the i960CA | Search only |
| RTEMS tested-BSP list | <https://devel.rtems.org/browser/rtems/c/TESTED?rev=feb93ede2729bceebcca3aa07ab0a008aa2a1fb8> | Lists i960rp / rxgen960 | Search only |
| OpenCores mirror of the rxgen960 configuration | <https://ftp.gwdg.de/pub/misc/opencores/cvs/or1k/rtems/make/custom/rxgen960.cfg%2Cv> | `-mrp -D__i960RP__` | Search only |

### 1.3 Simulators, emulators and related projects

| What | Link | Notes | Status |
| --- | --- | --- | --- |
| MAME i960 core | <https://github.com/mamedev/mame/blob/master/src/devices/cpu/i960/i960.cpp>; history <https://git.redump.net/mame/log/src/devices/cpu/i960> | Still receiving fixes in 2025 | Search only |
| DrItanium sim5, sim3, sim_ecore | <https://github.com/DrItanium/sim5>; <https://github.com/DrItanium/sim3>; <https://github.com/DrItanium/sim_ecore> | i960 Sx-oriented simulators; the repo's interpreter is sim5-based | Not opened |
| GDB `sim/i960` | <https://gnu.googlesource.com/binutils-gdb/+/gdb_5_2-branch/sim/i960/README> | KA/CA only, unfinished; last in GDB 5.2 | Search only |
| CGEN i960 description | <https://sourceware.org/cgen/gen-doc/i960.html> | Machine-readable instruction set | Search only |
| GDB i960 remote support | <https://ftp.gnu.org/pub/old-gnu/Manuals/gdb-5.1.1/html_node/gdb_156.html> | `target mon960`, `target nindy` | Search only |
| Sega Model 2 i960 lifter | <https://github.com/xandoxan65/segamodel2-tools/pull/1>; <https://raw.githubusercontent.com/xandoxan65/segarally95-recomp/HEAD/README.md> | Another i960 instruction-semantics reference | Not opened |
| NetBSD i80321 drivers | <https://nxr.netbsd.org/xref/src/sys/arch/arm/xscale/i80321reg.h?r=1.10>; <https://src.rcs.uwaterloo.ca/xref/netbsd-src/sys/arch/arm/xscale/i80321_aau.c> | BSD-licensed driver for the XScale successor; register compatibility unverified | Search only |
| Linux Mylex drivers | <https://github.com/torvalds/linux/blob/master/drivers/scsi/myrb.h> | Command definitions | Search only |
| FreeBSD `mly(4)` | <https://man.freebsd.org/cgi/man.cgi?query=mly&sektion=4&manpath=FreeBSD+8.0-RELEASE> | Driver notes | Search only |

### 1.4 Other package archives used

| What | Link | Status |
| --- | --- | --- |
| Freedoom 0.13.0 (Ubuntu build; not the project's pinned WAD) | <http://archive.ubuntu.com/ubuntu/pool/universe/f/freedoom/> (`freedoom_0.13.0-1_all.deb`, sha256 `b7dd8423…a77ae`) | Downloaded |
| PCI ID database | <http://archive.ubuntu.com/ubuntu/pool/main/p/pci.ids/> (`pci.ids_0.0~2026.10.24-1_all.deb`); upstream <https://admin.pci-ids.ucw.cz/read/PC/8086> | Ubuntu package downloaded |

## 2. Intel documents

Order numbers are Intel literature numbers. Most files sit on these mirrors:
`bitsavers.org` (also `bitsavers.mirrorservice.org`, `bitsavers.trailing-edge.com`,
`bitsavers.informatik.uni-stuttgart.de`, `ftp.mirrorservice.org/sites/www.bitsavers.org`),
`datasheets.chipdb.org/Intel/80960/` and `mark-ogden.uk/files/intel/publications/`.
All rows are "Search only" unless marked.

### 2.1 80960RS / RM / RN (the AcceleRAID 160's processor family)

| Document | Order | Link |
| --- | --- | --- |
| 80960RS datasheet | 273328-006 | <https://media.digikey.com/pdf/Data%20Sheets/Intel%20PDFs/80960RS.pdf> |
| i960 RM/RN Developer's Manual (register reference for the RS) | 273158-001 | <https://datasheets.chipdb.org/Intel/80960/manuals/27315801.PDF> |
| i960 RM/RN/RS Specification Update (errata) | 273164-003; later revisions May and Sep 2001 | <https://datasheets.chipdb.org/Intel/80960/specupdt/27316403.PDF>; listing <https://www.datasheetarchive.com/?q=gc80960rn100> |
| RM/RN initialization guide and code | 273166-001 | <https://datasheets.chipdb.org/Intel/80960/applnots/27316601.PDF> |
| 80960RM datasheet | 273156 | <https://datasheets.chipdb.org/Intel/80960/datashts/27315603.PDF>; <https://datasheet.octopart.com/GC80960RM100SL3YZ-Intel-datasheet-144932.pdf>; <https://theretroweb.com/chip/documentation/intel-gc80960rm100sl3yz-datasheet-66ddd710cabee938158800.pdf>; <https://static.datasheets.com/doc/5549271-intel-gc80960rm100-ds.pdf> |
| 80960RN datasheet | 273157-010 | <https://datasheets.chipdb.org/Intel/80960/datashts/27315703.PDF>; <https://www.yumpu.com/en/document/view/33248137/intelr-80960-rn-i-o-processor-datasheet> |
| RM/RN Design Guide | 273139-004 | <https://tvsat.com.pl/PDF/F/FC80960HD_int.pdf> |
| IQ80960RM/RN evaluation board manual | 273160-003 | <https://datasheets.chipdb.org/Intel/80960/manuals/27316003.PDF>; <https://usermanual.wiki/Document/27316003.1070748087/html>; <https://manualmachine.com/intel/iq80960rm/780722-user-manual/> |
| Migrating from 80960RP/RD to 80960RM/RN/RS | 273374-001 | Not found; title listed at <https://datasheetarchive.com/80960RM-datasheet.html> |
| Migrating B-step to C-step 80960RM/RN | — | Not found; title listed on datasheetarchive |
| RM/RN ACPI note | 273255 | Not found |
| Migrating from 80960RM/RN to 80303 | 273396-001 | <https://bitsavers.mirrorservice.org/components/intel/i960/80303/273396-001_Design_Considerations_Migrating_from_80960rm_rn_to_80303_200006.pdf>; <http://bitsavers.informatik.uni-stuttgart.de/components/intel/i960/80303/273396-001_Design_Considerations_Migrating_from_80960rm_rn_to_80303_200006.pdf> |

### 2.2 80303 (sibling part; for comparison and for a future 80303 card)

| Document | Order | Link |
| --- | --- | --- |
| Developer's Manual | 273353-001 | <https://www.bitsavers.org/components/intel/i960/80303/273353-001_Intel_80303_IO_Processor_Developers_Manual_May2000.pdf> (cited in repo) |
| Programming Guide and Initialization | 273395-005 | <https://www.bitsavers.org/components/intel/i960/80303/273395-005_80303_IO_Processor_Prog_Guide_and_Initialization_200104.pdf> (cited in repo) |
| Data sheet | 273358-009 | <https://www.bitsavers.org/components/intel/i960/80303/273358-009_80303_IO_Processor_Data_Sheet_200206.pdf> (cited in repo) |
| 80303/80302 Specification Update | 273355-010; 011US | <https://bitsavers.mirrorservice.org/components/intel/i960/80303/273355-010_80303_80302_IO_Processors_Specification_Upd_200305.pdf>; <https://cpu-galaxy.at/CPU/Ram%20Rom%20Eprom/Other_Intel_chips/other_intel-Dateien/GC80303_Datasheet.pdf>; <https://datasheet.octopart.com/GC80302-S-L5HS-Intel-datasheet-11897917.pdf>; <https://datasheet.octopart.com/GC80303/SL57T-Intel-datasheet-7629346.pdf>; <https://static.datasheets.com/doc/7695485-intel-gc80302sl5hs-ds.pdf> |
| Design Guide | 273308-006 | <https://bitsavers.mirrorservice.org/components/intel/i960/80303/273308-006_80303_IO_Processor_Design_Guide_200204.pdf> |
| IQ80303 evaluation board manual | 273401-001 | <https://bitsavers.mirrorservice.org/components/intel/i960/80303/273401-001_IQ80303_Eval_Platform_Board_Manual_200006.pdf> |
| Initialization Considerations | 273392-001 | <https://mark-ogden.uk/files/intel/publications/273392-001_80303_IO_Processor_Initialization_Considerations_200007.pdf> |
| MROMB Design Considerations | 273593-001 | <https://bitsavers.mirrorservice.org/components/intel/i960/80303/273593-001_MROMB_Design_Considerations_for_80303_200109.pdf> |
| IQ80315 evaluation platform | 253794-003 | <https://bitsavers.mirrorservice.org/components/intel/i960/80303/253794-003_IQ80315_IO_Processor_Eval_Platform_200408.pdf> |
| Intel SRCS14L RAID card (uses an 80303) | 251526-001, 251554-003, TA-620-1 | <https://bitsavers.mirrorservice.org/components/intel/i960/80303/raid/> |
| 80303 initialization code zip | — | `developer.intel.com/design/iio/docs/iop303.htm` (presumed dead; not found elsewhere) |

### 2.3 i960 Jx / JT core

| Document | Order | Link |
| --- | --- | --- |
| Jx User's Manual | 272483-001 | <https://www.bitsavers.org/components/intel/i960/272483-001_Intel_i960_Jx_Microprocessor_Users_Manual_Sep94.pdf> (cited in repo); full text <https://archive.org/stream/bitsavers_inteli9602MicroprocessorUsersManualSep94_32633088/272483-001_Intel_i960_Jx_Microprocessor_Users_Manual_Sep94_djvu.txt> |
| Jx Developer's Manual (covers the JT) | 272483-002 | <https://mark-ogden.uk/files/intel/publications/272483-002%20i960%20Jx%20Microprocessor%20Developers%20Manual-Dec97.pdf>; page-by-page <https://www.manualslib.com/manual/522595/Intel-I960-Jx.html> |
| 80960Jx Specification Update | 272852-006 | <https://datasheets.chipdb.org/Intel/80960/specupdt/27285206.PDF> |
| Upgrading JA/JF/JD designs to the JT | 273176-001 | <https://mark-ogden.uk/files/intel/publications/273176-001%20Upgrading%20Designs%20from%20the%203.3%20V%2C%205%20V%20Tolerant%2080960JA%2CJF%2CJD%20Embedded%20Processors%20to%20the%2080960JT-May98.pdf> |
| Jx family datasheet | — | <https://media.digikey.com/pdf/data%20sheets/intel%20pdfs/80960ja,jc,jd,jf,js,jt.pdf>; <https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/1121/80960JA,JC,JD,JF,JS,JT.pdf> |
| *i960 Processors and Related Products* handbook, Jan 1995 (JA/JF overview, C tools and GNU/960, MON960 chapters) | 272084 | <https://ftp.mirrorservice.org/sites/www.bitsavers.org/components/intel/i960/i960_Processors_and_Related_Products_Jan95.pdf> |
| Jx product highlights | 272506-04 | <https://datasheets.chipdb.org/Intel/80960/OVERVIEW/27250604.PDF> |
| JT press release | 1998 | <https://www.intel.com/pressroom/archive/releases/1998/EM031698.HTM> |
| Hx Developer's Manual (DEVICEID layout) | 272484-002 | <http://www.nj7p.info/Manuals/PDFs/Intel/272484-002.pdf>; <https://mark-ogden.uk/files/intel/publications/272484-002%20i960%20Hx%20Microrpcessor%20Devlopers%20Manual-Sep98.pdf> |

Useful single pages of the Jx manual on manualslib: compare-and-branch
[p.147](https://www.manualslib.com/manual/522595/Intel-I960-Jx.html?page=147), timing
[p.108](https://www.manualslib.com/manual/522595/Intel-I960-Jx.html?page=108), cache and
data RAM [p.76](https://www.manualslib.com/manual/522595/Intel-I960-Jx.html?page=76),
[p.79](https://www.manualslib.com/manual/522595/Intel-I960-Jx.html?page=79), cache lock
[p.177](https://www.manualslib.com/manual/522595/Intel-I960-Jx.html?page=177), `dcctl`
[p.152](https://www.manualslib.com/manual/522595/Intel-I960-Jx.html?page=152),
breakpoints [p.298](https://www.manualslib.com/manual/522595/Intel-I960-Jx.html?page=298),
memory templates [p.416](https://www.manualslib.com/manual/522595/Intel-I960-Jx.html?page=416),
JTAG [p.478](https://www.manualslib.com/manual/522595/Intel-I960-Jx.html?page=478).

### 2.4 i960 RP / RD (the DAC960PG's processor) and VH

| Document | Order | Link |
| --- | --- | --- |
| Rx Developer's Manual | 272736-002 | <https://datasheets.chipdb.org/Intel/80960/manuals/27273602.PDF> (cited in repo); <https://mark-ogden.uk/files/intel/publications/272736-002%20i960%20Rx%20IO%20Microprocessor%20Developers%20Manual-Apr97.pdf> |
| RP/RD Specification Update | 272918-019 | <https://datasheets.chipdb.org/Intel/80960/specupdt/27291819.PDF> (cited in repo) |
| RP/RD datasheets | 272737-003; 273001-002/-003 | <https://datasheets.chipdb.org/Intel/80960/datashts/27273703.PDF>; <https://datasheets.chipdb.org/Intel/80960/datashts/27300102.PDF>; <https://www.bitsavers.org/components/intel/i960/273001-003_i960RX_Data_Sheet_200108.PDF> |
| RP technical brief (1995) | — | <https://mark-ogden.uk/files/intel/publications/i960%20RP%20Processor%20A%20single-chip%20intelligent%20IO%20system-1995.pdf> |
| RP product brief | 272740 | <https://datasheets.chipdb.org/Intel/80960/PRODBREF/272740.HTM> |
| Cyclone and PCI-SDK User's Guide | 272577-002 | <https://mark-ogden.uk/files/intel/publications/272577-002%20i960%20Microprocessor%20Users%20Guide%20for%20Cyclone%20and%20PCI-SDK%20Evaluation%20Platforms-Apr96.pdf> |
| VH Developer's Manual (JT core with PCI) | 273173-001 | <https://datasheets.chipdb.org/Intel/80960/manuals/27317301.PDF> |
| VH Specification Update | 273174 | <https://datasheets.chipdb.org/Intel/80960/specupdt/27317403.PDF>; rev -011 <https://peertje.daanberg.net/drivers/intel/download.intel.com/design/i960/SPECUPDT/27317411.pdf> |
| VH datasheet | 273179 | <https://datasheets.chipdb.org/Intel/80960/datashts/27317903.PDF>; <https://media.digikey.com/pdf/Data%20Sheets/Intel%20PDFs/i960.pdf> |
| EVAL80960VH board manual | 273194-003 | <https://datasheets.chipdb.org/Intel/80960/manuals/27319403.PDF> |

### 2.5 Intel tools, monitor and evaluation kits

| Document | Order | Link |
| --- | --- | --- |
| Compiler User's Manual | 651230-003 (cited in repo); 651230-004 | <https://datasheets.chipdb.org/Intel/80960/manuals/65123003.PDF>; <https://datasheets.chipdb.org/Intel/80960/manuals/65123004.pdf> |
| Assembler User's Guide | 485276-006/-007 | <https://datasheets.chipdb.org/Intel/80960/manuals/48527606.PDF>; <https://datasheets.chipdb.org/Intel/80960/manuals/48527607.pdf>; <https://www.nj7p.info/Manuals/PDFs/Intel/485276-007.pdf> |
| Software Utilities User's Guide | 485277-006 | <https://datasheets.chipdb.org/Intel/80960/manuals/48527706.PDF> |
| Getting Started with the i960 tools | 485544-005/-006 | <https://datasheets.chipdb.org/Intel/80960/manuals/48554405.PDF>; <https://mark-ogden.uk/files/intel/publications/485544-006%20Getting%20Started%20with%20the%20i960%20Processor%20Development%20Tools-Dec98.pdf> |
| CTOOLS product brief | 281434-004 | <https://mark-ogden.uk/files/intel/publications/281434-004%20i960%20Microprocessor%20CTOOLS%20Application%20Development%20Tools-Mar98.pdf>; <https://datasheets.chipdb.org/Intel/80960/manuals/28143404.pdf> |
| gdb960 User's Manual | 485546-005 | <https://datasheets.chipdb.org/Intel/80960/manuals/48554605.pdf> |
| MON960 Debug Monitor User's Guide | 484290-006/-008 | <https://datasheets.chipdb.org/Intel/80960/manuals/48429006.PDF>; <https://mark-ogden.uk/files/intel/publications/484290-008%20MON960%20Debug%20Monitor%20User%20s%20Guide-Dec98.pdf> |
| MON960 release 3.2 notes | 675037 | <https://intel-vintage-developer.eu5.org/DESIGN/I960/PATCHES/675037.PDF> |
| MON960 source | — | Not found. Sold by Intel as "MON960D" (<http://intel-vintage-developer.eu5.org/DESIGN/PRICELST/CCOM7.HTM>) |
| QUICKval Getting Started | 632708-05 | <https://datasheets.chipdb.org/Intel/80960/manuals/63270805.pdf> |
| QUICKval reference card | 649788-003/-004 | <https://mark-ogden.uk/files/intel/publications/649788-003%2080960%20QUICKval%20Quick%20Reference%20Card-1998.pdf>; <https://peertje.daanberg.net/drivers/intel/download.intel.com/design/i960/MANUALS/64978804.PDF> |
| i960 benchmark report | 272950-001 | <https://intel-vintage-developer.eu5.org/DESIGN/I960/BENCHMAR/27295001.PDF> |
| 80960 Embedded ABI | 631999 | Not found; request thread <https://community.intel.com/t5/Processors/Looking-for-80960-Embedded-ABI-specification/m-p/1312894> |
| VxWorks 5.5 `cacheI960JxALib` reference | — | <https://bitsavers.org/pdf/windRiver/VxWorks-5.5/reference/cacheI960JxALib.html> |
| Vx960 5.0 Programmer's Guide | — | <https://bitsavers.mirrorservice.org/components/intel/i960/Vx960/Vx960_5.0_Programmers_Guide.pdf> |

### 2.6 Archive sites worth browsing directly

| Site | What it holds |
| --- | --- |
| <https://www.bitsavers.org/components/intel/i960/> and `…/i960/80303/` | Scanned Intel manuals, including the 80303 folder |
| <https://datasheets.chipdb.org/Intel/80960/> | Intel's original `manuals/`, `datashts/`, `specupdt/`, `applnots/`, `PRODBREF/`, `OVERVIEW/` folders |
| <https://mark-ogden.uk/files/intel/publications/> | Intel publications with full titles in the file names |
| <https://intel-vintage-developer.eu5.org/DESIGN/I960/INDEX.HTM> | Unofficial mirror of Intel's April 1997 Developers' Insight CD: manuals, app notes, tech notes, patches, tool lists. Copyright unclear ([discussion](https://classiccmp.org/mailman3/hyperkitty/list/cctalk@classiccmp.org/message/NZ6DBA5LTUQIVRWHOY6UN2XHTEIFWTT4/)). Pages seen: [literature list](https://intel-vintage-developer.eu5.org/DESIGN/LITCENTR/LITWEB/I960.HTM), [tools](https://intel-vintage-developer.eu5.org/DESIGN/I960/DEVTOOLS/I960.HTM), [MON960 app note](https://intel-vintage-developer.eu5.org/DESIGN/I960/APPLNOTS/3350.HTM), [big-endian note](http://intel-vintage-developer.eu5.org/DESIGN/I960/TECHNOTE/2638.HTM), [PCI-SDK](https://intel-vintage-developer.eu5.org/DESIGN/I960/DESIGNEX/27261201.HTM), [JF benchmarks](https://intel-vintage-developer.eu5.org/DESIGN/I960/BENCHMAR/2400.HTM), [Green Hills Mon960](https://intel-vintage-developer.eu5.org/DESIGN/ATT/S960_66.PDF) |
| <https://peertje.daanberg.net/drivers/intel/download.intel.com/design/i960/> | Browsable copy of a 2014 snapshot of `download.intel.com` ([background](https://daanberg.net/en/kennisbank/intel-end-of-life-drivers/)) |
| <https://archive.org/details/xd-povilus-160> | Intel "i960 Microprocessor Electronic Library" CD, 1995 |
| <https://www.datasheetarchive.com/?q=80960rm> | Listings that reveal document titles and revision dates |

## 3. Mylex card documents

| Document | Link | Status |
| --- | --- | --- |
| Linux README.DAC960 (names the processor per model) | <https://www.kernel.org/doc/Documentation/blockdev/README.DAC960> | Search only |
| AcceleRAID 160 Quick Installation Guide, DB11-000021-00 | <https://docs.broadcom.com/doc/12352355> | Search only |
| AcceleRAID 170LP Installation Guide, DB11-000024-00 | <https://docs.broadcom.com/doc/12352357> | Search only |
| AcceleRAID 170 Installation Guide, DB11-000022-00 | <https://docs.broadcom.com/doc/12352356> | Search only |
| AcceleRAID 352 guides | <https://docs.broadcom.com/doc/12352360>; <https://docs.broadcom.com/doc/12352361> | Search only |
| AcceleRAID 150/200/250 guide | <https://docs.broadcom.com/doc/12352359> | Search only |
| DAC960PG installation guide | <https://manualzilla.com/doc/7409909/mylex-dac960pg-installation-guide> | Cited in repo |
| Fujitsu DAC960 firmware packages | <https://support.ts.fujitsu.com/globalflash/ScsiController/DAC960PRL/V4.07-0-29_4.10-41/> | Cited in repo |

## 4. Mailing-list and project history

| Topic | Link |
| --- | --- |
| GCC 3.0 i960 return-value bug (Joel Sherrill, 2001) | <https://gcc.gnu.org/pipermail/gcc-bugs/2001-July/048655.html> |
| Proposal to deprecate i960 in GCC (2002) | <https://inbox.sourceware.org/gcc/20021003173232.GA1782@redhat.com>; <https://inbox.sourceware.org/gcc/3D9C8B8A.9020500@apple.com>; <https://inbox.sourceware.org/gcc/3D9C8FED.1070803@xbc.nu/T> |
| i960 bug reports closed as "target deprecated" | <https://inbox.sourceware.org/gcc-prs/20021119174139.31146.qmail@sources.redhat.com/T/> |
| "Broken for about 3 and a half years" (Jim Wilson, 2003) | <https://gcc.gnu.org/ml/gcc/2003-12/msg00216.html> |
| GCC 3.4 obsolete list | <https://gcc.gnu.org/pipermail/gcc-patches/2003-December/121039.html>; <https://gcc.gnu.org/pipermail/gcc-patches/2003-December/121172.html>; <https://gcc.gnu.org/gcc-3.4/changes.html#obsolete_systems> |
| Combined i960-coff build failure, PR 12025 | <https://gcc.gnu.org/pipermail/gcc-bugs/2003-August/088819.html> |
| `--enable-obsolete` problem in a Canadian cross | <https://gcc.gnu.org/pipermail/gcc-help/2007-February/062428.html> |
| Removal commit in GCC | <https://github.com/gcc-mirror/gcc/commit/a4a4b1d36476aaa60ebd05db0dfd16145dc72338> |
| GCC 3.3.6 i960 option documentation | <https://gcc.gnu.org/onlinedocs/gcc-3.3.6/gcc/Intel-960-Options.html>; <https://gnu.huihoo.com/gcc/gcc-3.3.6/gcc/Intel-960-Options.html> |
| GDB i960 obsoletion and removal | <https://sourceware.org/pipermail/gdb-patches/2002-August/018990.html>; <https://inbox.sourceware.org/gdb-announce/3D528FA3.7060502@ges.redhat.com/>; <https://www.sourceware.org/ml/gdb-patches/2003-02/msg00082.html> |
| binutils removal of i960 (2018) | <https://sourceware.org/legacy-ml/binutils/2018-04/msg00113.html>; ChangeLog <https://mirror.sitsa.com.ar/pub/NetBSD/NetBSD-release-10/src/external/gpl3/binutils.old/dist/gas/ChangeLog> |
| Simulator syscall table drops i960 | <https://gnu.googlesource.com/binutils-gdb/+/d485f8c7c2412382413419785d4371febd4eaeb1> |
| newlib: drop i960? (2023) | <https://sourceware.org/pipermail/newlib/2023/020846.html>; <https://sourceware.org/pipermail/newlib/2023/020838.html> |
| newlib i960 porting thread (2004) | <https://sourceware.org/pipermail/newlib/2004/002930.html> |
| Building mon960 (1999) | <https://sourceware.org/pipermail/crossgcc/1999-November/002569.html> |
| i960 cross-compiler recipe (1999) | <https://sourceware.org/pipermail/crossgcc/1999-October/002552.html> |
| RTEMS "i960 users .. speak now or LOSE!!" (2002) and the i960Jx port reply | <https://lists.rtems.org/pipermail/users/2002-October/005663.html>; <https://lists.rtems.org/pipermail/users/2002-October/039249.html> |
| RTEMS dropped i960 in 2005 | <https://trac.macports.org/ticket/31945> |
| Intel newsgroup: CTOOLS 6.5 source availability (1999) | <https://groups.google.com/g/intel.microprocessors.i960/c/FNlAsMokvHM> |
| Caution on adding CC clobbers to branches (aarch64) | <https://www.mail-archive.com/gcc-patches@gcc.gnu.org/msg379884.html> |

## 5. Patents that describe the mechanisms

| Patent | Subject | Link |
| --- | --- | --- |
| US 5,859,987 | Multiple configuration reset modes for an intelligent bridge | <https://patents.google.com/patent/US5859987> |
| US 6,324,609 B1 | Configuration-cycle disable bit in EBCR | <https://patents.google.com/patent/US6324609> |
| EP 0 834 135 B1 | I/O processor with integrated PCI-to-PCI bridge | <https://patents.google.com/patent/EP0834135B1/en> |
| WO 98/35295 | Intelligent I/O subsystems using PCI devices | <https://patents.google.com/patent/WO1998035295A1/en> |
| US 6,611,882 | Inbound and outbound message passing | <https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6611882> |
| US 6,772,097 | Retrieving I/O processor performance-monitor data | <https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6772097> |

## 6. Background and community

| What | Link |
| --- | --- |
| Ken Shirriff, "The complex history of the Intel i960 RISC processor" | <https://www.righto.com/2023/07/the-complex-history-of-intel-i960-risc.html> |
| EEVblog thread "intel 80960: anyone?" (2023) | <https://www.eevblog.com/forum/microcontrollers/intel-80960-anyone/> |
| cctalk thread on i960 tools (2022) | <https://classiccmp.org/mailman3/hyperkitty/list/cctalk@classiccmp.org/message/M4DLJG726MXOL2GSELPHTZV3CNBYL6ZU> |
| CPU Shack i960 type guide | <https://www.cpushack.com/i960ID.html> |
| CPU Shack on the 80303 | <https://www.cpushack.com/2009/01/19/cpu-find-of-the-day-intels-newold-io-processor/> |
| Intel press release on the 80303 (2000) | <https://www.intel.com/pressroom/archive/releases/2000/io062600.htm> |
| University lecture slides on the i960 RP messaging unit | <https://courses.cs.washington.edu/courses/cse477/99au/lectures/02-MicrocontrollersII/tsld020.htm> |
| Microprocessor Report articles | <https://www.cecs.uci.edu/~papers/mpr/MPR/ARTICLES/090802.pdf>; <https://www.cecs.uci.edu/~papers/mpr/MPR/19980914/1212en.pdf> |

## 7. Wanted: searched for and not found

- The 273374 migration note from RP/RD to RM/RN/RS.
- (Found later.) The RM/RN manual 273158 was opened after its host was allowed. Its
  memory-controller, bus-interface and EBCR tables are summarised in
  [i960-doom-offline-profiler/MEMORY-SYSTEM-STUDY.md](i960-doom-offline-profiler/MEMORY-SYSTEM-STUDY.md).
  It lists RM and RN device IDs only, not the RS value `2962`.
- A developer's manual specific to the 80960RS. The RS datasheet points to 273158.
- MON960 source and CTOOLS 6.5 source.
- The 80960 Embedded ABI, order 631999.
- The 80303 initialization code zip.
- BSDL files for the 80960RS, RM, RN or 80303.
- An i960 application note on Jx cache locking or code optimization.
- Any earlier Doom port to an i960, a QEMU i960 target, or an LLVM i960 backend.
