# i960 research download inventory (2026-11-29)

The downloadable manuals and source projects identified in [the research report](I960-RESEARCH-20261129.md) and [the external sources catalogue](I960-EXTERNAL-SOURCES.md) were collected at:

`/Users/mit/Documents/i960-research-library/`

The [local library README](/Users/mit/Documents/i960-research-library/README.md) describes the layout. The [per-file inventory](/Users/mit/Documents/i960-research-library/metadata/library-inventory.json) records 206 files, 682,783,951 bytes, SHA-256 for every file, and its source where known. The acquisition logs in the same `metadata/` directory record attempted URLs and failures. Large archives live outside Git; the repository already contains RTEMS 4.6.6, newlib 1.11.0, GCC 3.3.6 and binutils 2.27 source archives.

Updateable Git clones were added separately; see [the repository clone index](I960-REPOSITORY-CLONES-20261129.md). The file and byte counts above describe the original download set, before those clones.

## Acquired

| Group | Result |
| --- | --- |
| Intel and Mylex manuals | 75 standalone PDFs, including the 80960RS datasheet, RM/RN developer's manual, later VH specification update, 80303 developer's manual, RTEMS i960 supplement, MON960 documentation, Broadcom AcceleRAID 160 guide, and the user-supplied 1995 databook. |
| 1995 Intel i960 Electronic Library | Full 43 MB CD image from Archive.org, extracted locally. It adds 74 valid PDFs, including the 1994 Jx user's manual at `1995-intel-cd/MANUALS/272483_1.PDF`. |
| i960 source projects | Complete source snapshots of DrItanium GCC 11.3 and binutils 2.38, `sim5`, `sim3`, `sim_ecore`, `i960_sbc`, two Sega Model 2 i960 projects, and the source submodule of the CTOOLS/NINDY project. The CTOOLS/NINDY top-level archive is also present. |
| Historical toolchain | Official RTEMS 4.6 GCC 3.2.3, binutils 2.13.2.1 and GDB 5.2 sources, patches, and i960 spec files; GCC 3.4.6, GCC 2.95.3, Ubuntu GCC 2.95.4 source and patch, and binutils 2.29.1. |
| Card and simulator code | Linux `myrb.c`/`myrb.h`, Linux DAC960 documentation, MAME i960 core and disassembler, and CGEN i960 instruction reference. |
| Mechanism references | Four patent PDFs and two patent HTML copies, plus several saved RTEMS/GCC/GDB/FreeBSD technical pages. |

All 153 PDF files in the library open with `pdfinfo`; all 17 tar archives pass a full listing check. The CD image is recognized as an ISO 9660 filesystem, and its 74 PDFs are included in the PDF check. No firmware, remote PC, or card was touched.

## Remaining access gaps

- The CMU GNU/960 directory is visible, but its host's crawl rules disallow bulk mirroring `/afs/`. Its separate CTOOLS GDB/binutils source submodule was fetched from GitHub; MON960 source remains unfound.
- The catalogued RP/RD datasheet revision `273001-003` was denied; earlier `273001-002` and `272737-003` are local.
- The VxWorks 5.5 `cacheI960JxALib` HTML page denied access. The Vx960 programmer and reference manuals were obtained from another mirror.
- The EP and WO patent PDF hosts denied access; their full patent pages were saved as HTML.
- The catalogue's “Wanted” documents and code remain without verified copies: the 273374 migration note, Intel CTOOLS 6.5 source, 80960 Embedded ABI, and 80303 initialization zip, among others.

The catalogue's original status column describes Claude's earlier research environment. This inventory records the subsequent local acquisition.
