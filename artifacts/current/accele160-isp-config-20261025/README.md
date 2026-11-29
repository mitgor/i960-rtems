# Bounded ISP configuration probes, 2026-10-25

These are **offline, opt-in protocol probes** against the saved stock
AcceleRAID 160 image, not ISP12160 firmware execution or a physical card
test. The i960 interpreter build is SHA-256
`80a40a266c332a09430a1f27b5e0efb2043f2aa32a946b0948eecdb3b9deb864`;
the patched QEMU build is
`5ddb5e531a031fdf3f3d3be6a4ebfd423c12f4855d830b746f55d1257c2204a0`;
the experimental SeaBIOS is
`8c484e1baeede956ea585e1d96217263a892881b21eded2b6cda90615191248f`.

After the previously bounded ISP execute, version, and queue-registration
responses, stock firmware issues these configuration mailbox commands. The
opcode names follow FreeBSD's
[ISP mailbox definitions](https://raw.githubusercontent.com/freebsd/freebsd-src/releng/12.4/sys/dev/isp/ispmbox.h).

| Probe enabled | Observed request | Next unmodeled request |
| --- | --- | --- |
| Prior queue registration | — | `0x0032` SET RETRY COUNT, MB1=`0`, MB2=`2` |
| [Retry response](retry-ack-replay.log) | Exact `0x0032` response after both rings | `0x003a` SET RESET DELAY PARAMS, MB1=`1`, MB2=`1` |
| [Reset-delay response](isp-reset-delay-replay.log) | Exact `0x003a` response after retry | `0x0035` SET ACTIVE NEGATION, MB1=`0x30`, MB2=`0x30` |
| [Active-negation response](isp-active-negation-replay.log) | Exact `0x0035` response after reset delay | `0x004a` SET FW FEATURES, MB1=`0x16`, MB2=`0x30` |

Each response is individually opt-in and requires the previous setup and
observed mailbox operands. The [direct synthetic test](direct-guard-test.txt)
verifies that premature requests remain pending. The
[complete interpreter log](isp-active-negation-emu.log)
preserves the accepted requests and the stop at `0x004a`. These stubs simply
return mailbox success; they do not initialize SCSI electrical behavior,
execute an IOCB, or validate the QLogic image's runtime effects.

The coupled [actual x86 ROM run](stock-rom-450m-test.txt) submits its
`GET_CTLR_INFO` request through QEMU, then advances stock for 450 million
modeled i960 instructions. The [interpreter log](stock-rom-450m-emu.log)
reaches the same `0x004a` wait. Inbound doorbell remains `3`, inbound status
`7`, mask `0xffffffff`, and MU setup/dispatch/receive have zero visits. QEMU
had already stopped while those i960 instructions ran; this is a sequential
diagnostic replay, not full concurrent hardware simulation. The host request
has no completion.

An extended [900-million-instruction actual-ROM run](stock-rom-900m-timer-test.txt)
enables the exploratory timer interrupt entry. Its
[interpreter log](stock-rom-900m-timer-emu.log) records 145 delivered timer
interrupts, one startup-monitor initialization and tick, one scan
initialization and tick, and 137 controller-scan callback visits. It still
stops at ISP feature command `0x004a`; MU setup, poll, dispatch, and receive
each have zero visits. Doorbell/status/mask remain `3`/`7`/`0xffffffff`, so
the actual ROM request is still pending. This confirms that simply allowing
more timer-driven stock execution does not clear the current ISP boundary.

Further progress needs a trustworthy ISP feature response or actual ISP RISC
execution, plus a validated 80303 MU interrupt/DMA path. These data do not
support flashing another spare.
The observed `0x004a` request uses MB1=`0x16`, including bit `0x10` that is
absent from the four feature bits listed in the generic
[FreeBSD ISP header](https://raw.githubusercontent.com/freebsd/freebsd-src/releng/12.4/sys/dev/isp/ispmbox.h).
That is another reason to stop at this request rather than invent its
response.

Reproduce the actual-ROM gate with the saved stock image and experimental
builds, substituting their local paths:

```sh
python3 rtems/accele160/emulator/qemu/test_option_rom_coupled.py \
  --qemu /path/to/qemu-system-x86_64 --emulator /path/to/accele160-emu \
  --image /path/to/spare-stock.bin --bios /path/to/bios.bin \
  --seconds 5 --step-on-ack --allow-post-init-traffic \
  --explore-stock-isp-config --explore-timer-interrupt \
  --post-step-cycles 900000000
```
