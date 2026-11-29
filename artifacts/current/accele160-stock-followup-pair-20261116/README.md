# Stock ring follow-up DMA1 gate (offline)

`receipt.json` pins two Debian/QEMU replays of the stock i960 firmware with different guest DMA addresses. The opt-in model stages the exact guest slots, routes the pending MU interrupt through XINT7, and completes only the observed DMA1 descriptors. Stock firmware itself writes the status entries and outbound doorbell.

| Command | DMA1 local source | Model output SHA-256 | Status entry | Outbound |
| --- | --- | --- | --- | --- |
| IOCTL `0x11` health, 128 bytes | `c060c300` | `67dc9bba5de17ef407a77f5e3382a7d89fcc4e7f7b4f287d7e682baece59ff32` | `0200000000000000` (ID 2, status 0, residual 0) | `2` |
| IOCTL `0x05` physical device, 512 bytes | `c060c300` | `9e17de7358c0c4cb07a8a7a511c00157a17a38656412e778b69a80ca6b501a41` | `0100000000000000` (ID 1, status 0, residual 0) | `2` |

Raw local sources are `../accele160-stock-followup-source-20261116/stock-health-source-128.bin` and `../accele160-stock-followup-pdev-source-20261116/stock-pdev-source-512.bin`. The model output, status and slot clear have **not** been copied into the Linux guest for either follow-up command. The Linux probe is therefore still pending. This gate is offline evidence only and does not establish that the firmware is safe to flash.

Reproduce the machine check with `python3 rtems/accele160/emulator/qemu/verify_stock_followup_dma1.py --first-run artifacts/current/accele160-stock-followup-pdev-dma1-20261116 --repeat-run artifacts/current/accele160-stock-followup-pdev-repeat-20261116 --health-fixture artifacts/current/accele160-stock-followup-source-20261116/stock-health-source-128.bin --pdev-fixture artifacts/current/accele160-stock-followup-pdev-source-20261116/stock-pdev-source-512.bin --output /tmp/accele160-stock-followup-recheck.json`.
