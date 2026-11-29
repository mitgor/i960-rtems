# Native follow-up model comparison (offline)

`receipt.json` pins three Debian/QEMU runs before guest follow-up copying. The old observer completes neither follow-up command; the health image completes only IOCTL `0x11`; the full image completes IOCTL `0x11` and IOCTL `0x05`. Native DMA1 end-of-chain, model output SHA-256, direct ring status, outbound doorbell and report counters match the stock captures. See [stock follow-up gate](../accele160-stock-followup-pair-20261116/README.md) for the raw bytes and status entries.

This comparison does not complete the Linux probe. Guest copies were separately gated and checked in the [mirror receipt](../accele160-native-followup-mirror-pair-20261116/receipt.json).
