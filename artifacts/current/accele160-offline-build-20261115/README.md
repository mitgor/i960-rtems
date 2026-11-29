# Local offline i960 build and HST0 observer, 2026-11-15

This is an **offline, unflashed** diagnostic image for the second spare. It does not provide a PCI/MU host service and is not a safe cold-boot candidate. No remote host or card was accessed.

## Reproduction

OrbStack supplied an `ubuntu:22.04` `linux/amd64` container on the local Apple Silicon Mac. The preserved `linux-x86_64-installed.tar.xz` was extracted under `/Users/mit/Library/Caches/i960-offline-20261115/i960`, mounted at its original `/home/mit/i960` prefix. All 119 archived files/symlinks matched `artifacts/toolchain-20261011/installed-files.json`; `i960-coff-gcc -v` reported GCC 3.3.6. The RTEMS/Newlib source archives were copied into `/Users/mit/Library/Caches/i960-offline-20261115/i960-rtems-20261115/sources/`. The builder itself checked each source SHA-256 against `rtems/sources.json`.

Inside the Ubuntu container, with this repository mounted read-only at `/project` and the cache mounted at `/home/mit`:

```sh
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3 patch bzip2
python3 /project/rtems/build.py --work /home/mit/i960-rtems-20261115 --profile accele160
bash /project/rtems/accele160/native_rom/build.sh \
  /home/mit/i960-rtems-20261115/accele160 \
  /home/mit/i960/tools/bin /home/mit/i960-native-rom-20261115
```

The `accele160` support build linked its own known diagnostic (`kernel.elf`, 22,832 text bytes). Saved [RTEMS build log](rtems-build.log), [native build log](native-build.log), and [native binary/maps](build/) preserve the result. The support archive SHA-256 is `ae88cd30595652f39687b51f906b133717728f67bdf7d689799045f74aa7200f`; `context.o` is `c698bbf81676348bf4d81d816b5e6dbfe88be23ad227573bbd730d996d808366`; `libc.o` is `b6eb8418533e221b25b1b6bcd1d4ba4ad9557d4d0e760d5cc0c56eb64d8b6d37`. The original build objects were not archived, so binary identity with the remote's RTEMS library cannot be asserted. The unchanged 480-byte stage-two output **does** match the prior saved stage-two SHA-256 `08d9866a472e5f13864faf121b5d457154f3c4f88352b2dae0df49720ed2b0af`.

`pack.py` used this second spare's own verified stock capture, SHA-256 `0ca0f4b6dd08d2f71102c6dbb174dfd1b151bce53f943bc571f66a85c9d6e943`. Its [receipt](pack-receipt.json) identifies the new [1 MiB image](native-observer-second-spare.bin), SHA-256 `da6969a3987df6cb6798fc2e0ca338c9e42f9796705bd5f7e07d03809c648231`, and the 16,192-byte RTEMS payload, SHA-256 `4ca9551f89ddd21170ce713b8f9d9f0bd19e965e12e49eff48734825521eb5f0`. The [diff receipt](diff-receipt.json) shows the only difference from the prior native second-spare image is 14,688 bytes within the payload region `0x47000..0xbff5f`; reset block, descriptor, x86 option ROM, stage-two, and trailer are unchanged. The 15 native-ROM Python tests and the `host_startup.c` C test pass.

The local i960 interpreter reached the RTEMS `PASS` report and parked after **1,610,815** instructions. Its 16-word [trace](native-emu.log) contains `HST0`: bridge and RAID PCI command registers zero, inbound doorbell/status zero, inbound mask `0xffffffff`, readiness flags zero. The [prior native image](old-native-emu.log) still reaches `PASS` and parks at instruction 1,608,278. The [same-cycle comparison](host-state.json) shows stock is also still early at instruction 1,610,815. Only later does the exploratory stock replay reach board kind `0x20` and PIRSR `0x0e`. The interpreter starts with a **hypothetical** reset selector 11 and uses other unverified MMIO placeholders; the `HST0` values are simulation output, not physical measurements.

Next: model and drive the first actual host request against both stock and native images, then implement the minimum native PCI/MU startup needed for the request. The image is kept as an offline diagnostic and must not be flashed based on this result.

## First host request, three-way replay

The bounded QEMU/SeaBIOS harness was run for five seconds against this spare's stock image, its old native image, and the new `HST0` image with identical ROM and host settings. [The three-way checker](../../../rtems/accele160/emulator/qemu/compare_three_requests.py) validated the saved [receipt](three-way-request.json). All three runs issued the same 64-byte `GET_CTLR_INFO` mailbox (SHA-256 `d03eb1b43395dd4bd04b93a57559e1e907245bad20ee69f3291ad6c5e006184c`), requesting 512 bytes at guest DMA `0x9f3e0`. PCI identity, configuration prefix, BAR prefix, and mailbox submission also matched. Stock advanced to its next startup stage after the initial host ACK; both native images remained parked. None completed the command in this five-second replay. Each QEMU BAR trace was capped at 4,096 logged accesses; the apparent matching prefix is bounded by that cap. The modified SeaBIOS, reset selector 11, and interpreter MMIO placeholders remain exploratory.

The same request and its stock completion are available in the earlier opt-in [stock firmware replay](../accele160-isp-bus-reset-20261115/README.md), which uses synthetic no-device ISP statuses and an interrupt-routing counterfactual. That stock result is a useful response-format reference, but it is not a measurement of physical card timing or a native implementation. The next offline task is to isolate the stock's minimum PCI/MU readiness and command delivery path, keeping each modeled response traceable to saved firmware behavior.

## First stock response fixture

The diagnostic stock replay was repeated with the second spare's stock image. It advanced 450 million instructions to the ISP scan queue, supplied 15 synthetic absent-device responses through forced vector `0x42`, then advanced 400 million more instructions until the MU receiver unmasked. The host mailbox was restored at DMA `0x9f120`, and a forced MU vector `0x62` let stock consume it. The harness compared all 128 output words against stock's local DMA source and saved the verified [512-byte reply](stock-get-ctlr-info-reply.bin). Its SHA-256 is `f6c00df3cd9e814b19876281d2f01623c9d4d6237325b9be502ace2258bda822`. The [fixture metadata](first-controller-info-fixture.json) ties the response to the exact request, DMA descriptor, status words and [run log](stock-reply-run.log). The response contains `AcceleRAID 160` and this spare's serial from its saved descriptor. Those fields must be generated from each card's own descriptor; copying this reply verbatim into another card would be wrong.

The first two attempts failed the harness's ISP queue and MU unmask checks, respectively. The final run passed with the required startup intervals. Synthetic ISP results, direct vector sources, and unverified reset/MMIO assumptions remain in the model. No native code yet consumes the request or returns this reply, and the physical card's response was not captured.
