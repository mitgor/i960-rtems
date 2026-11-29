# First stock memory-ring reply: bounded offline analysis

The raw files are [status](../accele160-stock-ring-dma1-completion-20261116/model-first-status-8.bin) and [output](../accele160-stock-ring-dma1-completion-20261116/model-first-output-1004.bin) from the second spare's verified stock image (SHA-256 `0ca0f4b6dd08d2f71102c6dbb174dfd1b151bce53f943bc571f66a85c9d6e943`). The model-side capture is in the paired [QEMU log](../accele160-stock-ring-dma1-completion-20261116/qemu.log). No physical card or native RTEMS completion is implied.

| Evidence | Value |
| --- | --- |
| First status ring entry, eight raw bytes | `01 00 00 00 ec ff ff ff` |
| `myrs_stat_mbox` decode from saved [myrs.h](../accele160-ping-handler-20261016/myrs.h) | ID `1`; status `0`; sense length `0`; signed 32-bit residual `-20` |
| Output | 1004 bytes, SHA-256 `a3f72f98e18667d7c80eebac996b77f465bce5d5024a8b3ec3c70d2a285572f8` |
| DMA1 descriptor at `0xc0611320`, recorded by QEMU | `[0, 0x0611d400, 0, 0xc060c300, 0x000003ec, 0x3f]`: local `c060c300` to host `0x0611d400`, `1004` bytes |
| Legacy first controller-info response | [512-byte raw reply](../accele160-offline-build-20261115/stock-get-ctlr-info-reply.bin), SHA-256 `f6c00df3cd9e814b19876281d2f01623c9d4d6237325b9be502ace2258bda822` |

The new output's first 512 bytes match that legacy reply **byte for byte**; bytes 512 through 1003 are all zero. A separate saved legacy replay has the same 512-byte SHA-256. The current `myrs_ctlr_info` schema is 1024 bytes, so this captures only its first 1004 bytes; the last 20 reserved bytes are unobserved. The status residual is an observed `-20`. In the installed stock runtime, `c004ec70..c004ec88` computes the status residual as command-object word `+4` minus word `+0x2f0`; these object values were not captured, so the meaning of `-20` is not yet established.

The output fields supported by both raw bytes and [myrs.h](../accele160-ping-handler-20261016/myrs.h) are: PCI bus type `0x03` at offset 1, AcceleRAID 160 controller type `0x20` at offset 2, `PCI` bus name at `0x10`, `AcceleRAID 160  ` controller name at `0x20`, firmware version bytes `06 00 05 00` at `0x40`, and eleven ASCII serial digits `10112504772` at `0x60..0x6a` followed by NUL. The serial matches bytes `0x384..0x38e` of the second spare's `XLYM` flash descriptor at offset `0xe0000` in its [stock image](../accele160-second-spare-20261026/rawflash-0/data.bin). The first spare's descriptor carries `10112502782` at the same location. This establishes that the captured reply includes card-specific data; it does not prove the stock firmware's internal sourcing path. The current native composer reads descriptor `+0x384` explicitly.

The model-side first status and output changed, but the paired QEMU log still reports **guest status eight zero bytes and unchanged guest output SHA-256** after steps. Thus the guest-facing bridge or interrupt/completion path remains to be proven. Do not treat the model-side reply as a Linux driver bind or native firmware gate.

A second independent [stock replay](../accele160-stock-ring-dma1-repeat-20261116/run.txt) has now saved its own [status](../accele160-stock-ring-dma1-repeat-20261116/model-first-status-8.bin) and [output](../accele160-stock-ring-dma1-repeat-20261116/model-first-output-1004.bin). Both are byte-for-byte equal to the first capture: status SHA-256 `eb12a4d5e6aa0dabecceaec8bea8ff0477fdc3358f315009de7c04231b095fec`, output SHA-256 `a3f72f98e18667d7c80eebac996b77f465bce5d5024a8b3ec3c70d2a285572f8`. The guest bridge result must still be evaluated separately from those model-side replies.
