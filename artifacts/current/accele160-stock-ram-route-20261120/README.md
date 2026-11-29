# Stock-firmware RAM dispatch proof, no flash write

On boot `1648696d-2a45-459d-b341-b8f36681b86c`, the sole Slot 5
AcceleRAID 160 still had stock flash SHA-256 `0ca0f4b6...6e943`. A guarded
BAR probe found stock IOCTL `0x8f` dispatch word `0xc0023790` at
`0xc00234fc` and an all-`0xff` loader page at `0xc000f000`. PIATVR returned
to `0xc0000000` with the default page unchanged.

A 28-byte i960 RAM stub was placed at `0xc000f900`, and only the volatile
dispatch word was pointed at it. One zero-DMA `0x8f` command ran. The stub
wrote `RAM1` at `0xc000f800`, then branched to the original unsupported
handler. The host saw the marker and stock completion status 2/residual 0.
The host restored the dispatch word and whole loader page to their exact
preimages and unloaded its command module. A second read-only BAR probe
confirmed the original table-page hash and all-`0xff` loader page. A guarded
full READIMAGE afterward matched the same stock flash SHA-256. No erase,
program or FLASHIMAGE command was issued.

This proves a volatile code-entry route on this boot. Host BAR restoration
does not prove that the i960 has invalidated cached dispatch data or
instructions. Do **not** send another `0x8f` command on this boot. A cold
power cycle and new same-boot paired stock reads are required before the
next RAM-only test.

The next payload `flash-id.bin` is 372 bytes linked at `0xc000f900`, SHA-256
`9d8c16c7cac0d93c0bdbbd2a9d35afc6b24a12b8e9bde934d625e58cc004a64e`.
It calls the separately tested Intel `FF/90/FF` ID/lock reader, records
the flash array byte and board-control byte before/after, then branches to
the original stock unsupported handler. It contains no erase or program
instruction and has **not run on the card**. The host launcher
`host/accele160/flash/run_stock_flash_id.py` rejects the marker boot ID;
the attempted same-boot invocation stopped at that gate before touching
PCI or RAM. The Intel-ID logic passed six local tests in the S3 model.

The successful marker proves that stock firmware can execute a temporary
RAM payload without being flashed. The upcoming ID/lock read can distinguish
some flash-device conditions, but cannot determine why stock FLASHIMAGE
returned status 2, nor measure VPP during a write.
