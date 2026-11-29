# Controller command and shutdown correction — 2026-10-18

The new module passed physical-card, default-launcher and normal reboot
acceptance. systemd shutdown fell from the observed 90-second Xorg timeout to
3.388 seconds; the host stopped answering ping within 10.64 seconds of the
fixed reboot request.

The admission command intentionally remains pending while exclusive RTEMS owns
the AcceleRAID. It cannot be cancelled by declaring a timeout: its completion
pointer, parent module, firmware mailbox and DMA allocations must stay alive.

The source change in `host/accele160/ram_admit/admit_command.c` retains the
previously tested private `accele_ram_admit` queue and adds:

- Drain stock `monitor_work` before submitting operation 13, while stock
  firmware still owns the device. Do not hold `dcmd_mutex` during that drain.
- Resume stock monitoring only after a real firmware response, outside shutdown.
- Register a reboot notifier that gates new submissions without waiting for
  outstanding commands, completing them artificially, or releasing their pins.
- Serialize the mailbox submission with that gate. If shutdown arrives before
  submission, return `-ESHUTDOWN` with `submitted=0`; submitted commands keep
  waiting for the real firmware response.
- Expose `monitor_paused`, `shutting_down` and `submitted` status fields.

There is no firmware write, GPU-driver change, SSH setting change, forced module
unload, PCI unbind or DMA-buffer release. The ordinary Mylex driver and all
controller structures keep their original ABI. A manual stock discovery command
must still never be issued while exclusive RTEMS owns the card.

`test_shutdown.py` compiles the actual worker/notifier functions against a fake
controller and exercises finite return, shutdown before worker execution,
shutdown during monitor drain, and shutdown during a submitted command. The
pending-command case asserts that the notifier has neither completed nor
released the firmware command. It is an ordering/lifetime test, not a substitute
for a kernel or physical card test.

The new module builds against the host's exact `6.8.0-138-generic` headers. Its
SHA-256 is `313af2acae9e740dfb90e10e053beeca47efe9cfd5d0bfa74c1cdd07abd28c15`.
The original pinned `myrs.h` SHA-256 matches
`4e6b8d12cee6a289c2deab6d2e57d44b7fbe902dc5cee59c2a44385d729b8924`.

An isolated copy of the active fault/console bundle is staged at
`/home/mit/i960-shutdown-safe-20261018/bundle`, with explicit launcher
`/home/mit/.local/bin/i960-doom-shutdown-safe`. Its inventory differs only in the
admission module, its included C source and the corresponding manifest hashes.
The original bundle is preserved. The existing streaming owner now selects
the corrected clone of its original FIFO bundle, as recorded below.

## First physical-card result

On boot `361fef2b-2a1c-4b71-b3f8-1b7ffeb03435`, two full firmware readbacks
passed before startup. Doom rendered 64 audited DMA frames with 32 independent
PIO comparisons and 5,045 engine WAD reads. Game STOP and final global QUIE
passed with the full-bank/ownership audits. Status stayed
`started=1 done=0 monitor_paused=1 shutting_down=0 submitted=1`; the only blocked
worker was `accele_ram_admit`, with no blocked `myrs_monitor` or shared `events`
worker. The corrected command remains intentionally pinned until reset.

The old module took 373.18 seconds from the start of SSH polling to SSH return
on the clearing reboot. `old-module-reboot.json` records that observation; it
includes shutdown, firmware startup, Linux boot and polling latency.

A separate default bundle is cloned from the existing FIFO streaming owner's
bundle. Its card kernel, engine, WAD, DMA module and other commands remain
byte-identical. Only the new admission module, its included source, manifest
pins and the bridge's exact admission-module override differ. The original
bundle stays archived. The streaming owner wrapper and its one manifest hash were updated after
the fixed-module reboot. Both original files are backed up outside the gateway
at `/home/mit/i960-shutdown-safe-20261018/owner-launcher-before` and
`gateway-manifest-before.json`. The gateway code, public wrapper and transport
remain unchanged.


## Reboot and default-launcher acceptance

The fixed module was left loaded with its real command still pending for a
normal reboot; no NVIDIA pre-unload or PCI unbind was used. The prior boot log
shows reboot requested at uptime 207.181359 and systemd reaching its reboot
target at 210.569852: **3.388493 seconds**, without the Xorg timeout. Ping was
first observed down at 10.64 seconds. SSH was independently verified by
22:59:11 CEST, 133.29 seconds after the request, on new boot
`cda0b08e-83e2-4e7c-b740-a7bac666308e`; Wi-Fi key login also passed. The polling
subprocess timed out once during startup, so 133.29 seconds is an observation
bound, not an exact first-available SSH timestamp.

The original streaming launcher's corrected FIFO bundle then rendered **575
frames**, including **32 independent paired PIO/DMA comparisons**, and all
5,045 engine WAD reads. Normal game STOP passed and left its owner idle and
restartable. Stock monitoring stayed paused, with only the intentional private
admission worker waiting. SSH and both owner/streaming services were active.
The first test bundle's first 32 images also match the preceding unmodified
bundle's pixels and palette exactly.

`acceptance.tar.xz` contains the exact module, source/header, manifests, two
card sessions, four guarded full firmware readbacks, frame/guard receipts,
baseline image comparisons, wrapper backups and shutdown events. Replay with:

```sh
python3 artifacts/current/controller-shutdown-safe-20261018/verify.py
python3 host/accele160/ram_admit/test_shutdown.py
```

The fake-controller race tests also passed with the Linux host compiler. The
exact kernel module compiled successfully without a kernel API error. Firmware
and card executable images were never programmed or replaced. Older archived
bundles remain pinned to their historical modules; the ordinary Doom streaming
launcher selects the corrected bundle. This qualifies normal **reboot** for the
retained card; final ACPI power-off/fan stop was not tested in this session.

## Normal configuration restored

A second fixed-module reboot cleared the acceptance session and full-frame debug
capture. SSH returned on boot `40672c47-6cbd-423c-ac60-0c7e63f1bc30` in **109.75
seconds** from polling start. Key login to Wi-Fi `.80` passed again. The normal
streaming launcher was then started with its ordinary defaults: no frame limit,
no full-frame debug capture, and its normal paired-frame setting. The source
bundles and their backups remain available on the host.
