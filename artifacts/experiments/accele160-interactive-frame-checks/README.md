# Interactive Doom with periodic frame checks

This experimental RAM1 runner uses the RC1 Doom engine. With the RC1 native RTEMS environment running on the card, the Linux host can load the runner into RAM. From this directory, run either launcher with the WAD path and a new receipt directory.

```sh
sudo ./play.sh /path/to/doom2.wad /tmp/doom-play-01
sudo ./benchmark.sh /path/to/doom2.wad /tmp/doom-bench-01
```

Interactive play checks frame 1 and every multiple of 32. The 256-frame benchmark checks every frame. The host requests the interval at startup and checks the card's echo. Every frame is copied, sequenced and acknowledged. Pixel corruption confined to an unchecked frame can pass undetected. RC1 clients using the updated host retain every-frame checks with RC1 images.

## Offline replay

The emulator executed the linked card callbacks for 256 frames in each mode, cycling through 168 captured RC1 frame slots. It compared every staged byte to the corresponding input, checked the stride gaps, and independently verified each scheduled FNV digest. All three staged byte streams had the same SHA-256. The replay models an immediate host acknowledgement.

| Runner and path | Frames | Card instructions per staging operation |
| --- | ---: | ---: |
| RC1, checked | 256 | 327,780 |
| Candidate benchmark, checked | 256 | 295,035 |
| Candidate interactive, frame 1 | 1 | 295,036 |
| Candidate interactive, multiples of 32 | 8 | 295,038 |
| Candidate interactive, unchecked | 247 | 65,677 |

Counts include policy selection, copy, optional hash and generation store up to the first publication fence. Hardware timing and full-game FPS require a card run. See [replay.json](replay.json) for the stream digest and counts. To repeat with the same ordered capture files, run from the repository root:

```sh
pypy3 docs/research/i960-doom-offline-profiler/tools/frame_stage_periodic.py /path/to/ordered/slots/*.bin
```
