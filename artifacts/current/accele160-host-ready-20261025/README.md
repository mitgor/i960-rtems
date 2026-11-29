# Stock firmware host-readiness gate (offline, 2026-10-25)

The saved stock image reaches its decompressed runtime, then waits at
`c0052e1c` until the local PCI command word at `0x1204` has bits 1 and 2
set and the bridge command word at `0x1004` has bit 2 set. This explains why
the earlier isolated i960 run never reached its MU interrupt setup. The
physical working card exposes a RAID device at PCI function 1; the current
QEMU probe models only that function and does not yet convey host PCI
configuration writes to these local command registers.

`probe_host_ready.py` adds **exploratory test inputs** over the emulator's
local socket. It stages `0x1204=6` and `0x1004=4` independently and together.
In the 60-million-instruction stock boot plus one-million-instruction step:

| Staged command registers | Gate loop hits | Gate exits |
| --- | ---: | ---: |
| Neither | 19,608 | 0 |
| ATU only | 18,868 | 0 |
| Bridge only | 19,608 | 0 |
| Both | 0 | 1 |

After both command words are staged, stock waits for bit 1 in inbound doorbell
register `0x1320` (`c0052e80`). The modeled LP mailbox request rings bit 0,
so it does not satisfy this condition. A separate test-only `D 2` host event
lets us trace past the wait; it is **not** a claim that QEMU or a real host
has posted that event during boot. Stock then calls `dcctl 0`, which exposed
the interpreter's missing cache-disable operation. The interpreter now models
`dcctl` operations 0 and 1 as cache state changes, without cache timing, per
[Intel's i960 Rx manual](https://datasheets.chipdb.org/Intel/80960/manuals/27273602.PDF)
§6.2.23.

With both PCI commands and the synthetic bit-1 doorbell staged, an additional
80-million-instruction step remained fault-free and did not return to either
readiness wait. It sampled a timed delay routine at `c00505f0` near the
bounded stop. The MU unmask was not observed (`unmask=0`), and no command
completed. The test checks faults and gate behavior, not a faithful full-card
boot. No live PCI or flash access was used in these runs.

Regression checks after the `dcctl` change: `stock_loader_gate.py` passed
with runtime entry at cycle 48,565,709; `candidate_scheduler_gate.py` passed
with 64 worker iterations and park code 0; `test_inbound_mu.py` passed its
register checks while explicitly reporting completion pending. The whole-card
comparison gate remains inconclusive. The QEMU LP mailbox submission gate also
passed for the saved stock image, with the exact 64-byte request received by
the controller model and completion still unmodeled.

Source: [host-readiness probe](../../../rtems/accele160/emulator/probe_host_ready.py),
[emulator evidence](../../../rtems/accele160/emulator/EVIDENCE.md).
