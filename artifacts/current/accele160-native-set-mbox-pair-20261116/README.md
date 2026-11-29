# Sixth mailbox paired offline gate

`receipt.json` is the machine-checked result from `rtems/accele160/emulator/qemu/verify_native_set_mbox.py`. The old five-reply image (`6432d1ff7647d74ff2e4b12fb8d3d40c7323bd5eff618c80be290206338a8f4e`) leaves the sixth `SET_MEM_MBOX` request pending. The new image (`64f4b18a53b19c4b17cb50b9f2a4ee25354a3c624174f6882f60a4fa0b0c0f03`) reaches the same request and completes it: the i960 model actually raised outbound bit 1 and returned OMR0 ID 1/status 0 and OMR1 `0x420`; QEMU reflected that completion to the Linux guest, which then issued host IDB `0x10`.

The QEMU bridge is opt-in (`--explore-native-set-mbox`) and accepts only the observed sixth packet shape and bounded, aligned guest DMA ring addresses. It does not return ring command data. The two sixth mailbox hashes differ because Linux allocates dynamic guest addresses in separate runs; the gate checks shape and observed completion, not byte-for-byte mailbox identity.

This is an emulator result, not physical card validation or a flashing decision. See `accele160-native-set-mbox-negative-20261116/` and `accele160-native-set-mbox-positive-20261116/` for full logs.
