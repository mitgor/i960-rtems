# Native RAM1 application probe

`APP1` is the first RAM-only persistent application protocol for the native
RTEMS card. It occupies words 128..138 of the existing RAM1 control page;
RAM1 owns words 0..39. The one-page probe never accesses flash, DMA, or card
interrupt registers. It publishes a ready record, echoes a PING challenge,
requests the first 4 KiB of Doom 2 through `WAD1`, accepts STOP, and returns a
fixed word. It invalidates the i960 data cache before reading host-written
commands. `WAD1` uses control words 160..170 and the former RAM1 upload page
only after the image has been sealed.

The host `run_probe.py` holds the existing single-card lock, uploads and seals
the image, starts RAM1 RUN without waiting for its final ACK, handles APP1,
then waits for the final RUN ACK after STOP. The host validates the exact
14,604,584-byte WAD SHA-256 before answering a bounded WAD request, and the
card validates the reply FNV and IWAD directory bounds. This establishes the
launch and read shape needed by a long-running Doom application. The old
`run_ram_payload.py --run`
remains suitable for short return-value tests.

Cross-build with `build_probe.sh TOOLCHAIN_BIN OUT_DIR` on the Linux host.
The result is a 4 KiB RAM1 image and a SHA-256/chunk-FNV manifest. Running
`run_probe.py` without `--live` validates image, manifest, and the pinned WAD.
`--live`
requires a freshly booted card with RAM1 idle. The current physical boot has
already run APP1 and remains in RAM1 state 3; do not try another payload on it.

The physical test on serial `10112500320`, boot
`d874e2a3-c31c-46d5-8ff0-286afe33c9a9`, passed. The 4 KiB image SHA-256 was
`57fab21fd16b1b5bbb39c3364997d80f6e430eb2001d725bd208e096e39ec285`.
The card answered PING, requested WAD offset 0 length 4,096, verified FNV
`0xbae9dc41`, accepted STOP, and returned `0x9601a001`; see the
[live receipt](../../../artifacts/current/accele160-native-doom2-ram1-20261124/app1-probe/app1-wad-live.json).
PIATVR was restored and the PCI function remained enumerated. Flash writes: 0.

`build_stage.py` packages the already relocated optimized engine with a tiny
RAM1 copy/verify program. It copies to `0xc0600000`, zeroes the engine BSS,
checks the whole file FNV, publishes `STG1` and returns **without running the
engine**. On boot `559b1d26-7861-49f5-b513-8ff80cb50bc0`, this passed on
the card: FNV `0x1fdc2765`, 435,656 file bytes, 819,856 memory bytes. The
[receipt](../../../artifacts/current/accele160-native-doom2-ram1-20261124/engine-stage/engine-stage-live.json)
records the exact payload. It is still the Freedoom-profile engine, used only
to prove RAM layout and relocation. The current RAM1 session is state 3.

This is a transport probe, not Doom. It has one WAD read but no general WAD
service, framebuffer, keyboard or browser URL. A failed or interrupted live run can leave RAM1
one-shot state pending until card reset; the host reports uncertainty rather
than sending another RUN.

## Doom 2 runner

`build_runner.py` packages the exact relocated Doom 2 engine with the
RAM-only callback supervisor. The default build stops after one checked frame;
`--continuous` keeps the engine running for `run_browser.py`. Both use the
private `0xc06e0000..c06effff` stack and guarded upper-bank heap. The card
copies frames into 16 odd 4 KiB pages at `0xc07d1000` because the PCI window
cannot read even pages. A frame is reusable only after the host validates its
FNV and ACKs its exact sequence. The copy and FNV run in one word-wise pass.
ENG1 control words 192..219 and keyboard
words 224..226 are disjoint from RAM1 and WAD1 controls. STOP returns through
RAM1; a new run requires a card reset. No flash code is linked.

The live first-frame receipt and image, and the persistent browser result,
are documented in
[`artifacts/current/accele160-native-doom2-ram1-20261124/README.md`](../../../artifacts/current/accele160-native-doom2-ram1-20261124/README.md).

### Optional upper-bank cache experiment

`build_runner.py --continuous --lower-app-pages` keeps the stock LMT while
moving the Doom app's control and WAD reply to `c0705000` and `c0707000`.
`--continuous --cache-upper` uses the same exchange pages and temporarily
maps LMT1 over `c0800000..c0ffffff`. The ROM's RAM1 control remains at
`c0805000`. The cache build checks the exact stock LMT registers/status
before changing them, restores and checks them before returning to RAM1,
and refuses to return to the ROM if restoration fails. The host selects
matching images with `run_browser.py --lower-app-pages` or `--cache-upper`;
its lower-page claim rejects unexpected non-app data. Both variants are
RAM-only and require a fresh boot for each RUN. The [matched Doom 2 FPS
receipts](../../../artifacts/current/accele160-native-doom2-ram1-20261124/PERFORMANCE-INVESTIGATION.md)
show 10.94 FPS cache-off and 13.27 FPS cache-on.

`pack_engine_ram.py --destination 0xc0810000` and
`build_runner.py --continuous --cache-upper --engine-cached` put the
optimized Doom 2 engine at `c0810000..c08d828f` and move the arena start to
`c08e0000`. The host requires `run_browser.py --cache-upper --engine-cached`
for this image. Its first bounded MAP01 run reached 16.48 FPS over frames
40–200, made 3,246 WAD reads and returned cleanly. The smaller arena has
766,145 bytes above the prior measured owned-heap peak; other levels need
their own fit checks. No flash write is involved.
