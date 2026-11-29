# Next Linux ring boundary after two native replies

The [bounded coupled receipt](../accele160-native-followup-mirror-pair-20261116/receipt.json) confirms that the native RTEMS image supplied the exact stock 128-byte health and 512-byte physical-device replies to the Linux guest. Linux then asserted host IDB `0x10` for two more commands. QEMU captured their exact 64-byte slots and deliberately did not forward these later doorbells to the i960 model or copy any response to the guest. The `myrs` probe has not completed.

The final bounded run saved [slot 3](slot3-64.bin) at guest DMA `0x063400c0` (SHA-256 `99417e5c16863b97091f2716cc632ce51762e227c826d593bec2608cbfe13343`). Its first word is `0x50200001`; bytes 4–7 and 40–43 are `1004`; byte 21 is `0x01`; bytes 32–39 select output DMA `0x0611c800`. This is another observed controller-info-shaped request, with no model completion in this run.

The final bounded run saved [slot 4](slot4-64.bin) at guest DMA `0x06340100` (SHA-256 `4918611d29a8d16195723805d46e982273d05d705cb4953493ea46412f5923d7`). Its first word is `0x10020103`; bytes 4–7 and 40–43 are `36`; bytes 8–15 contain `0x0000000006181000`; bytes 32–39 select `0x06188300`. No command semantics or reply are assigned yet. The prior, unbounded exploratory run is retained as `slot3-prebound-64.bin` and `slot4-prebound-64.bin`; its dynamic addresses and slot 4 ID differ.

Next work would start with stock firmware observation of these exact slots, including their status and DMA writes, before any native handler or guest mirror is added. All evidence here is offline; no card was flashed or tested.
