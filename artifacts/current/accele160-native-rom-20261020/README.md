# Native-ROM offline prototype — built 2026-10-20, revised 2026-10-25

The build in `build/` contains cross-linked stage-two and minimal RTEMS bytes,
maps, and symbols. `native-rom-prototype.bin` is a complete 1 MiB **offline,
unflashed** image, SHA-256
`3f97745c76bd2d5e71a5ee143c9c9fec86bdb6a9d4a4b1202093eb944767909c`.
It preserves the stock reset block, descriptor, diagnostics, and x86 BIOS. It
has never booted on hardware and must not be treated as a flash-qualified
candidate. Sources, layout, exact build command, and limits are in
[native_rom/README.md](../../../rtems/accele160/native_rom/README.md).
