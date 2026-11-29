# Offline controller-info reply composer, 2026-11-16

The new [`controller_info.c`](../../../rtems/accele160/native_rom/controller_info.c)
composes the 512-byte `GET_CTLR_INFO` reply observed in the exploratory
second-spare stock interpreter replay. It takes product bytes from flash offset
`0xf0040` and the serial from that card's descriptor at `0xe0384`. It rejects
an unexpected `XLYM` descriptor, product, serial format, or output size before
writing any output. All other nonzero fields are recorded stock-replay values,
whose meanings and stability have not yet been proved on physical hardware.

Host C with AddressSanitizer and UndefinedBehaviorSanitizer reproduced the
saved second-spare reply byte for byte. The same composer accepted the first
spare's stock image, used its different serial (`10112502782`), and produced
the same remaining 501 bytes. The legacy i960 GCC 3.3.6 toolchain compiled
the source under `-mrp -Os -ffreestanding` in the local amd64 container.

Reproduce the host check from the repository root:

```sh
cc -std=c99 -Wall -Wextra -Werror -fsanitize=address,undefined \
  rtems/accele160/native_rom/controller_info.c \
  rtems/accele160/native_rom/test_controller_info.c -o /tmp/test-controller-info
/tmp/test-controller-info \
  artifacts/current/accele160-second-spare-20261026/rawflash-0/data.bin \
  artifacts/current/accele160-offline-build-20261115/stock-get-ctlr-info-reply.bin \
  artifacts/current/accele160-spare-rom-20261025/rawflash-0/data.bin
```

The component is now linked into a separate, opt-in
[native emulator image](../accele160-offline-reply-model-20261116/README.md),
which verifies the flash mapping and local reply byte for byte. It performs
no host DMA or MU completion. Next, model bounded DMA1 output and MU
completion against the captured stock transaction.
The first spare's pre-beep POST failure remains unexplained. This work is not
flash clearance.
