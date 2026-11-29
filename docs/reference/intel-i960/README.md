# Intel i960 source documents

Downloaded 2026-11-29 from the listed public mirrors. Each local file opens with Poppler; source mirror links are included in the table. These are reference documents, not proof of AcceleRAID register behavior. Check the exact part and stepping before applying a procedure.

| File | Pages | SHA-256 | Source |
| --- | ---: | --- | --- |
| [272483002-jx-developers-manual.pdf](272483002-jx-developers-manual.pdf) | 578 | `a952b50702bc7e6772e88fdb7dda6db31dafeb20da36d00d82f6c2139b097ff7` | [original mirror](https://mark-ogden.uk/files/intel/publications/272483-002%20i960%20Jx%20Microprocessor%20Developers%20Manual-Dec97.pdf) |
| [272852006-jx-spec-update.pdf](272852006-jx-spec-update.pdf) | 28 | `5fec1d4040c674c6f316d2e2aec0e2ca22a762a79add7da754fe49b92107b297` | [original mirror](https://datasheets.chipdb.org/Intel/80960/specupdt/27285206.PDF) |
| [27315801-rm-rn-developers-manual.pdf](27315801-rm-rn-developers-manual.pdf) | 876 | `94eada9a29bfe3d49a076b1d35e07dbf79b6e1821a4c678ffd35857749ae2865` | [original mirror](https://datasheets.chipdb.org/Intel/80960/manuals/27315801.PDF) |
| [27316003-iq80960rm-board.pdf](27316003-iq80960rm-board.pdf) | 86 | `4c88457e229579666642c9c645f3482511bd3686227fecf0db5b851107a566ae` | [original mirror](https://datasheets.chipdb.org/Intel/80960/manuals/27316003.PDF) |
| [27316403-rm-rn-rs-spec-update.pdf](27316403-rm-rn-rs-spec-update.pdf) | 22 | `8dd895772b51baa9e935407305b1e6efccbd2dc39abf5e08b352c4eebbf2a7a5` | [original mirror](https://datasheets.chipdb.org/Intel/80960/specupdt/27316403.PDF) |
| [27316601-rm-rn-initialization.pdf](27316601-rm-rn-initialization.pdf) | 32 | `b7b5b700a2feaa0e07e35d485b193d1cb72edfb2763c9b4d3e4c94055a0be266` | [original mirror](https://datasheets.chipdb.org/Intel/80960/applnots/27316601.PDF) |
| [273176001-ja-jf-jd-to-jt.pdf](273176001-ja-jf-jd-to-jt.pdf) | 10 | `b7e1e511eb48bc72924ba949b9554c5e030d6c1b6727190e8514b65cfe47d37e` | [original mirror](https://mark-ogden.uk/files/intel/publications/273176-001%20Upgrading%20Designs%20from%20the%203.3%20V%2C%205%20V%20Tolerant%2080960JA%2CJF%2CJD%20Embedded%20Processors%20to%20the%2080960JT-May98.pdf) |
| [27332806-80960rs-datasheet.pdf](27332806-80960rs-datasheet.pdf) | 52 | `afcb7b393fe91314aab6a99989084d89a50e45530529a07c3f18cca230e7281e` | [original mirror](https://media.digikey.com/pdf/Data%20Sheets/Intel%20PDFs/80960RS.pdf) |
| [273396001-rm-rn-to-80303.pdf](273396001-rm-rn-to-80303.pdf) | 10 | `009396f682aa2e7c7707660e78776097ee28e87f058c5c60970928159562c072` | [original mirror](https://bitsavers.mirrorservice.org/components/intel/i960/80303/273396-001_Design_Considerations_Migrating_from_80960rm_rn_to_80303_200006.pdf) |
| [48527706-i960-utilities.pdf](48527706-i960-utilities.pdf) | 390 | `4dcfdde0d07daff84149da9890ced840d3b34e7ed84dbe80f35a8842b5b783c9` | [original mirror](https://datasheets.chipdb.org/Intel/80960/manuals/48527706.PDF) |
| [65123004-compiler-users-manual.pdf](65123004-compiler-users-manual.pdf) | 366 | `19d45e8a949616ca798800698cb81da7726f6f8813c64dbc2f5f4b7955dbab5b` | [original mirror](https://datasheets.chipdb.org/Intel/80960/manuals/65123004.pdf) |
| [484290006-mon960.pdf](484290006-mon960.pdf) | 256 | `7365c5591542000ad5510fe3d9013d2b88113a6bf5b662cfa71bf3dd0f904973` | [original mirror](https://datasheets.chipdb.org/Intel/80960/manuals/48429006.PDF) |
| [485276007-i960-assembler.pdf](485276007-i960-assembler.pdf) | 243 | `2d72b7c34d57be7d820058726fd34250fbac267d4fbad779a2a54bf569ba79bb` | [original mirror](https://www.nj7p.info/Manuals/PDFs/Intel/485276-007.pdf) |
| [485544006-tools-getting-started.pdf](485544006-tools-getting-started.pdf) | 36 | `40332e572b324c9094eeee1b519c83a6a92072c7bd91abfbd1515e942dd1add8` | [original mirror](https://mark-ogden.uk/files/intel/publications/485544-006%20Getting%20Started%20with%20the%20i960%20Processor%20Development%20Tools-Dec98.pdf) |
| [485546005-gdb960.pdf](485546005-gdb960.pdf) | 282 | `eae199cb51e4be797aee6866d9bcc7a4da636df1b6ae24d88442b87962609dd5` | [original mirror](https://datasheets.chipdb.org/Intel/80960/manuals/48554605.pdf) |
| [63270805-quickval-getting-started.pdf](63270805-quickval-getting-started.pdf) | 432 | `0739f0a534d554a64f9a0471eaff497ab1c6c97e5ffca41ebde157ef5ad546ad` | [original mirror](https://datasheets.chipdb.org/Intel/80960/manuals/63270805.pdf) |

The 273164-003 PDF cover says **RM/RN**, although the later RS datasheet lists order 273164 as the RM/RN/RS specification update. Verify applicability and seek newer revisions before treating every listed erratum as RS-specific.

The RM/RN to 80303 migration note identifies differences; 80303 register descriptions must not be assumed identical on the 80960RS.
