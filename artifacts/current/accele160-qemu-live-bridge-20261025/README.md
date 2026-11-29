# QEMU–i960 live RAM bridge, 2026-10-25

The QEMU `1069:0050` PCI probe now connects BAR0's odd page
`0x1000..0x1fff` to the i960 interpreter through a local Unix socket.
PCI config register `0x44` starts at `0xc0000000`; a read at BAR0 `0x1f00`
therefore reaches controller RAM `0xc0001f00`. Changing `0x44` to
`0xc0001000` moves that host read one controller page forward. These
addressing rules match the earlier measured PIATVR/odd-page aperture tests.
The even BAR page and low LP mailbox registers still use the local probe
buffer and do not have controller semantics.

Tests ran on the Linux x86-64 host at `192.168.2.80` using only saved 1 MiB
images. The working card was not accessed and the remaining spare was not
installed or programmed.

| Input | SHA-256 | QEMU read at `0x1f00` | Remap/write/alias test |
| --- | --- | --- | --- |
| Spare stock | `fadd2b0f6ed9bb88d7c846edd235e5e222cbe3a990b694115c5fa66170e7a816` | `00000000` | PASS |
| Exact failed-spare candidate | `6f16d71310d75937b5f3961b1faae81eab3258a29371c8505d788c50c545e3bd` | `32544753` (`SGT2`) | PASS |

The qtest wrote `0x12345678` to BAR0 `0x1ef0`, then overwrote its second byte
with `0xab` and read back `0x1234ab78`. It changed PIATVR to `0xc0001000`
and observed a different word, then restored PIATVR and read `0x1234ab78`
again. Both images passed. The [gate output](gate.txt) also records the static
BAR regression, standalone
i960 ISA probe, pinned stock loader gate and pinned candidate scheduler gate
also passed after the change. The tested QEMU binary SHA-256 is
`d57b206213af915d4fa6e977a19b11caca2e28527bf5859d496cfae029ba6ccd`;
the tested i960 emulator SHA-256 is
`fe7744ab28117d6a5a34433d81bac6580db1a0c67235e667338836361ffcc180`.

The controller run reaches its previous terminal checkpoint before accepting
host requests; the socket then reads and writes the interpreter's actual RAM.
This does not model concurrent execution. The stock and candidate values
above show a working host-visible path and a firmware-dependent observation,
but they do not explain the physical pre-beep failure. No host mailbox
command, DMA or interrupt has been implemented. Linux's pinned `myrs` source
selects its DAC960 LP register path for device `0x0050`; its IDB/ODB and
hardware mailbox registers are at BAR0 `0x20`, `0x2c` and `0x10`. A real host
command replay must model those registers and guest DMA, then compare a saved
stock completion against the candidate. Flashing remains unjustified.
