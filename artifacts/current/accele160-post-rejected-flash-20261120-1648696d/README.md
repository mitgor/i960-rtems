# Cold-boot verification after FLASHIMAGE rejection

The HP Z400 beeped and booted Linux with the same sole AcceleRAID 160 card in
Slot 5. Boot ID `1648696d-2a45-459d-b341-b8f36681b86c` differs from the
attempt boot. The guarded stock `myrsread` first bind passed.

Two independent full 1 MiB selector-9 READIMAGE captures (`read0/`, `read1/`)
returned status 0, residual 0, and unchanged DMA guards. They are byte-identical
to each other and to both pre-attempt stock reads from boot
`48e3bca2-1670-45bd-b136-a9b35d92301f`, SHA-256
`0ca0f4b6dd08d2f71102c6dbb174dfd1b151bce53f943bc571f66a85c9d6e943`.

Thus the single FLASHIMAGE request that returned status 2 in less than a
millisecond did not persistently change any of the 1 MiB flash bytes. The
experimental native writer is **not installed**. No retry has been issued.

The current spare's stock runtime bytes match those of the previously flashed
Slot 5 card; their complete stock images differ only in the per-card descriptor
region (`0xe0000..0xeffff`). This narrows the cause to card state, hardware,
descriptor-dependent behavior, or command admission; it does not identify it.
Do not treat status 2 as evidence of a specific electrical fault.
