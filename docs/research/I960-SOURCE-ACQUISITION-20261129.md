# i960 source acquisition and toolchain assessment (2026-11-29)

This follows [the research report](I960-RESEARCH-20261129.md). The first 16 Intel PDFs downloaded and opened with Poppler are indexed with source URLs, page counts, and SHA-256 hashes in [the document library](../reference/intel-i960/README.md). They total about 19 MiB. The expanded local acquisition is indexed in [the download inventory](I960-DOWNLOAD-INVENTORY-20261129.md). The user-provided 1995 databook has also been copied into that local library; its JA/JF and compiler chapters are historical context rather than an RS register reference.

## Source trees and limits

| Candidate | Verified local acquisition | Assessment |
| --- | --- | --- |
| [CMU GNU/960 mirror](https://www.cs.cmu.edu/afs/cs/project/cmcl/OldFiles/link.vcnectar/gnu960/src/) | Directory index opens and lists `gcc960`, `gcdm960`, `gmpf960`, `mon960` and related trees. A bulk mirror was not made because the host's crawl rules disallow `/afs/`. | Potential original profile-driven toolchain and monitor source. License, buildability and RS/JT targeting need inspection before use. |
| [CTOOLS/NINDY mirror](https://github.com/biggestsonicfan/i960-CTOOLS-with-NINDY) | The 23 MiB archive is saved outside Git at `/Users/mit/Documents/i960-research-library/toolchains/i960-ctools-nindy-master.tar.gz`; SHA-256 `cdedf0b2462170bf72fe1eb3e0443e2bdb53ba24ede44859af0c46f904c3bcb8`. Its `binutils-gdb` submodule is **not contained in that archive**; the separate submodule source snapshot is now at `/Users/mit/Documents/i960-research-library/source-archives/ctools-binutils-gdb-submodule-master.tar.gz`. | Useful for compiler archaeology. Its historical binaries need a compatible host and must not replace the current compiler without an ABI/correctness/performance comparison. |
| [DrItanium GCC i960](https://github.com/DrItanium/gcc-i960-11.3.0) | Full validated source archive now at `/Users/mit/Documents/i960-research-library/source-archives/gcc-i960-11.3.0-main.tar.gz`; the earlier three backend-file copies remain available. | Promising experimental compiler. The examined `i960.md` clobbers CC in four `bbs`/`bbc` patterns, but its two compare-and-branch patterns still lack the CC clobber addressed by [our six-pattern patch](gcc-i960-cc-clobber/README.md). Therefore it is **not yet a safe drop-in replacement** for Doom or firmware. Check this against an actual build and tests. |
| [DrItanium binutils i960](https://github.com/DrItanium/binutils-i960-2.38) | Full validated source archive now at `/Users/mit/Documents/i960-research-library/source-archives/binutils-i960-2.38-main.tar.gz`; the earlier assembler-file copy remains available. | Potential modern-host assembler/linker; no demonstrated correctness or advantage over the pinned binutils 2.27. |

The existing GCC 3.3.6/binutils 2.27 toolchain remains the build reference. The new condition-code patch passes offline tests in the Claude branch, but has not been compiled into the remote toolchain or tested on the real card. In particular, never infer from a newer GCC version that an inherited i960 backend bug is fixed.

## Priority for integration

1. Cross-check our RS register code against 273158-001 and the RS datasheet, then obtain a later 273164 revision that explicitly covers RS. The downloaded 273164-003 cover says **RM/RN**; the RS datasheet cites the document number but not that early revision.
2. Rebuild the pinned GCC 3.3.6 with the six-pattern patch in an isolated prefix, run the recorded side-function differential and full Doom replay, then compare exact on-card behavior before changing the standard toolchain.
3. Evaluate modern GCC only after the same CC fix, i960 object ABI, RTEMS link, and deterministic Doom comparisons pass. Any performance claim needs matched physical runs.

No firmware, flash, remote PC, or live card was touched during this acquisition.
