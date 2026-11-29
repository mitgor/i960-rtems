# Stock-spare RAM loader candidates

This directory contains a new native RTEMS ROM with a separate `RAM1` host
upload service. The first payload is a 4 KiB flat i960 image that returns
`0x9601abcd`. The resident image retains UPD1 staging, PCI retry release, and
the hidden option ROM. No flash writer is linked. `RUN` enters an admitted RAM
payload from the resident RTEMS task. The first physical test must use only
the tiny return-value payload; Doom is not yet ported to this resident ABI.

Two candidate images have identical stage-two and RTEMS executable bytes but
preserve their respective stock card descriptors:

| Stock image SHA-256 | Candidate | Candidate SHA-256 |
| --- | --- | --- |
| `0a951782a7ccd1855746ffeb3a1b64563287bc56e0dce77d63b79c71ec3b502a` | `native-ram-loader-original.bin` | `44ee92f0cd7280dfd52a416a733c39513242aa98f54124f16c30a1b3c101b19e` |
| `0ca0f4b6dd08d2f71102c6dbb174dfd1b151bce53f943bc571f66a85c9d6e943` | `native-ram-loader-second.bin` | `461076e18d2c2ae2583f8b3ffbd7f92e2524ed01b60c2519ce50eeac5f37f4b3` |

The native cross-build produced `stage2.bin` (1,536 bytes) and `rtems.bin`
(21,216 bytes). `interpreter-ram1-gate.json` and
`interpreter-ram1-second-gate.json` passed upload, bad-chunk rejection, seal,
and actual execution in the i960 interpreter. Both images passed
`qemu-post-gate.json` and the S3 command-model replay. The exact stock/candidate
pairs are pinned in `preflight.py`, and its tests pass. The Linux host upload
tool passed its offline manifest review; it has not yet been run on hardware.

**Neither candidate has been flashed or physically booted.** The stock spare
must be installed alone in Slot 5, cold boot, and yield two same-boot guarded
full reads. Only the candidate whose pinned stock hash exactly matches those
reads may be staged and flashed. After a successful flash, cold boot and
confirm PCI retry release, RTEMS `PASS`, UPD1 idle, and RAM1 idle before the
first RAM upload. A flash status of zero alone is not a boot result.
