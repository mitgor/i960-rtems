# Stock slot 3/4 static decoding, 2026-11-16

These are **request** facts only. No stock slot 3 or slot 4 output, status, residual or outbound-doorbell completion was observed at this stage. The raw 64-byte guest slots are [slot 3](../accele160-native-next-boundary-20261116/slot3-64.bin) and [slot 4](../accele160-native-next-boundary-20261116/slot4-64.bin). Field layout and enum names come from the saved Linux [`myrs.h`](../accele160-ping-handler-20261016/myrs.h), particularly `union myrs_cmd_mbox` and its `SCSI_10` arm.

| Field | Slot 3 | Slot 4 |
| --- | --- | --- |
| ID | 1 | 3 |
| Opcode | `0x20` IOCTL | `0x02` SCSI_10_PASSTHRU |
| Control | `0x50` DMA-to-host and no-autosense | `0x10` DMA-to-host |
| Transfer length | 1004 | 36 |
| IOCTL / CDB | `0x01` GET_CTLR_INFO | `12 00 00 00 24 00` SCSI INQUIRY, allocation 36 |
| Physical selector | not used | LUN 0, target 0, channel 0, controller 0 |
| Timeout byte | 0 | `0x55` (value 21, scale minutes in saved schema) |
| Sense | none | 14 bytes to dynamic DMA `0x06181000` in this run |
| Data destination | dynamic DMA `0x0611c800` in this run | dynamic DMA `0x06188300` in this run |

The source fixture for slot 4 has CDB length 6 at byte 21, CDB at bytes 22–27, and one 36-byte SGE at bytes 32–43. The inquiry destination and sense buffer are guest DMA addresses, not card constants. Slot 3 is the same command type as first ring slot 0 but this observation does not establish that stock returns identical bytes or status on a repeat.

The stock QEMU follow-up model first completed only slots 1 and 2 in its own memory. A strict guest-visible mirror of those observed completions then allowed the stock Linux guest to submit the later slots. Model-only completion must not be reported as observed guest behavior.

A subsequent [stock Linux guest trace](../accele160-stock-followup-guest-mirror-20261116/qemu.log) mirrored only the verified stock health and physical-device completions and then produced [stock slot 3](stock-slot3-64.bin) and [stock slot 4](stock-slot4-64.bin). Slot 3 is byte-identical to the bounded native-guest fixture, SHA-256 `99417e5c16863b97091f2716cc632ce51762e227c826d593bec2608cbfe13343`. Stock slot 4 has the same SCSI INQUIRY layout but request ID `0x0183` and different dynamic DMA addresses; its SHA-256 is `437e583b469fcfa86fc5c9896d462ae98e8b5b460ec15ac8962bed9fd24fd5a5`. The model did not forward events 3/4 to the stock i960 or copy any result to the guest in this run.

The later bounded stock [slot-3 run](../accele160-stock-next-event3-20261116/qemu.log) and [repeat](../accele160-stock-next-event3-repeat-20261116/qemu.log) did forward slot 3 to the stock i960. The [machine receipt](slot3-repeat-receipt.json), checked by [`verify_stock_next_event3.py`](../../../rtems/accele160/emulator/qemu/verify_stock_next_event3.py), passes with different guest output DMA addresses. Both runs show the real stock DMA1 descriptor `[0, dynamic output DMA, 0, 0xc060c300, 1004, 0x3f]`, the same 1004-byte output SHA-256 `a3f72f98e18667d7c80eebac996b77f465bce5d5024a8b3ec3c70d2a285572f8` as the first ring reply, raw status at base+24 `01000000ecffffff` (ID 1, success, residual −20), slot 3 clear, cursor base+256, and outbound bit 2. These completions are model-side only; no stock slot-3 guest copy or slot-4 firmware result is claimed from these two runs.

The later [slot-4 stock trace](../accele160-stock-scsi-event4-20261116/qemu.log) first mirrored that exact slot-3 completion into Linux, then forwarded the observed six-byte INQUIRY passthrough to the stock i960. The [bounded no-completion receipt](slot4-boundary-receipt.json), checked by [`verify_stock_scsi_boundary.py`](../../../rtems/accele160/emulator/qemu/verify_stock_scsi_boundary.py), confirms that stock cleared slot 4's first word and advanced the command cursor to base+320. After 20 million model instructions, status at base+32, 16-byte sense window, and 36-byte data window remained zero; DMA1 was idle and outbound doorbell remained zero. Linux subsequently requested a controller reset (`IDB 0x08`), which QEMU logged as unmodeled. These observations do not establish why the stock command failed to complete in the model. The sampled final IP `c0035f7c` also appears in earlier stock traces and is not evidence of a SCSI-specific wait. No native INQUIRY response should be inferred from this bounded gap.

One [read-only ISP forensic replay](../accele160-stock-scsi-isp-forensics-20261116/qemu.log) located the next external boundary. The [forensic receipt](slot4-isp-boundary-receipt.json) verifies that the ISP request producer (mailbox 4) advanced from 30 to 31 when slot 4 ran, while ISP response producer (mailbox 5) and firmware response consumer stayed at 15. The stock firmware wrote a new 64-byte type `0x09` request at ISP request entry 30, saved as [raw IOCB](isp-slot4-request-entry30.bin), SHA-256 `b82f81445c86b9428e2bc0a674fbc7a26025a494abc5d03d00ef141c65a6a7b8`. Its CDB byte is `0x12` and its data DMA matches the Linux slot-4 output address. The emulator does not execute ISP RISC code, so no response to this new IOCB was produced in the bounded replay. This is the first observed missing modeled transition. The physical controller's SCSI result and the stock status/data/sense bytes remain unknown; inventing a no-device result would overstate the evidence.
