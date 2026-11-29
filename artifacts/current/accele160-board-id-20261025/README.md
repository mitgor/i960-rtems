# AcceleRAID 160 post-boot board-byte capture, 2026-10-25

The original working AcceleRAID at `0000:37:09.1` was the only installed
controller. The remaining stock spare was not installed or programmed. On boot
`d6818bde-e292-44ca-979d-612fb48154c4`, the exact-BDF `myrsread` driver
bound cleanly. Two independent guarded 1 MiB READIMAGE captures returned
status/residual/DMA-guard changes `0/0/0` and SHA-256
`1c4995ada54f944265c11f346177708351b4ff5a1003ba232f7e39b6a74b89bd`.
This is the accepted operation-13 firmware.

The [52-byte returning probe](../../../host/accele160/board_id_probe/probe.S)
uses the same `ldob` address and width as the stock reset block at
`feffd200..feffd20b`: it reads one byte from `0xe0400000` and puts it in the
existing operation-13 result word. Its binary SHA-256 is
`1d33a4f2299bcdf6433f1aafe179180068b7e904c1ea49472e46ba87f2eb50fb`.
Two separate RAM calls returned `0x0b` (low-five-bit selector 11), in 21.067
and 20.999 ms. The session rejected wrong hash, entry and nonce manifests;
it audited all allocator owner/count records and restored the loader and
staging pages. The host PIATVR finished at `0xc0000000`, the stock descriptor
was idle, and no command module remained loaded. No flash command was issued.

Run the offline replay from the repository root:

```sh
python3 host/accele160/board_id_probe/verify.py \
  artifacts/current/accele160-board-id-20261025
```

This observes the register **after stock firmware boots**. The emulator's
first read is in reset at cycle 56. Although it has the same address and
width, the capture does not establish the power-on value or behavior of the
register across reset writes. The two same-boot calls also do not establish
the value on the other physical card.

Using 11 as an exploratory initial value with the original card's saved
stock image and original-card native-ROM candidate moved their first trace
divergence to cycle 1,354,523. Stock still reached the model's loader error
loop at cycle 2,440,651; candidate stopped on a simulated CPU fault at cycle
1,603,473. The model still reports unmodeled register accesses and has not
validated stock runtime boot or host POST. These are emulator limitations,
not a hardware pass or a cause for the programmed spare's POST failure.

Subsequent [i960 instruction fixes](../accele160-emulator-isa-20261025/README.md)
resolved that stock loader error: the model now reaches the stock runtime
entry with CRC `d93addd1`. The measurement remains post-boot only, and host
POST emulation remains incomplete.
