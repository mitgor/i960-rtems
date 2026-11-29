# Local Mac AcceleRAID 160 simulation, 2026-11-15

Host: Apple Silicon (`Darwin arm64`). All runs were local and read saved images. No physical card or remote machine was accessed.

## What runs here

- The i960 controller interpreter builds as an x86_64 Mach-O binary and runs under Rosetta: `rtems/accele160/emulator/build/accele160-emu`. The upstream sim5 core requires x86 extended-real support. The local build uses `clang++ -arch x86_64`.
- The custom QEMU 6.2.0 x86 system emulator with the two AcceleRAID PCI functions is installed at `/Users/mit/Library/Caches/i960/qemu-6.2.0/build/qemu-system-x86_64`. It is an ARM64 host binary and runs the x86 BIOS via TCG. The QEMU 6.2.0 source archive's SHA-256 is `68e15d8e45ac56326e0b9a4afa8b49a3dfe8aba3488221d098c84698bca65b45`. The device source is `rtems/accele160/emulator/qemu/accele160.c`; the installer is `install_probe.py` in the same directory.
- The experimental SeaBIOS image is `artifacts/current/accele160-bcv-gate-20261025/bios.bin`. It passes the device BDF to the Mylex legacy boot callback; it is **not** the HP Z400 BIOS.

`build.sh` now chooses the x86_64 target on Apple Silicon. The copied sim5 core clears AC/PC/TC during `begin()` so reset is deterministic on this host; before the fix, the ISA microprogram fell into its fail loop at `feff00dc` because PC priority was uninitialized. The copied sim5 core also uses Clang/GCC's `__builtin_issignaling` for a floating-point classification path.

## Local results

| Check | Result |
| --- | --- |
| `test_isa.py` | PASS: bit tests, signed/unsigned comparisons, scans and `modpc` |
| `test_interrupt.py` | PASS: vector `0x82`, nested call and return IP |
| `test_timer0.py` | PASS: prescale/reload/pending bit; CPU delivery is a separate opt-in model |
| First-spare stock image | Interpreter reaches stock runtime at cycle `48,565,709`; 60M-cycle bounded run ends in budget, not a full card boot |
| Exact first-spare failed image | Interpreter reaches RTEMS worker PASS after 64 iterations, then parks; no host boot proven |
| QEMU PCI/BAR test | PASS: `8086:2962` bridge and `1069:0050` RAID function, 8 KiB BAR |
| QEMU PCI command mirror | PASS: stock exits first readiness gate; later doorbell remains pending in this bounded test |
| SeaBIOS test boot sector, valid Mylex option ROM | Not reached in eight seconds; ROM polls card BAR (`4096` logged accesses, cap) |
| SeaBIOS test boot sector, disabled Mylex ROM signature | Reached; zero Mylex BAR accesses in that run |
| Coupled SeaBIOS + i960, stock and candidate | Both submit identical controller-info mailbox; stock reaches next stage at `c001c1fc`, candidate remains at RTEMS park `c0010030`; mailbox completion remains unmodeled |

The stock image is the first spare's own 1 MiB backup, SHA-256 `fadd2b0f6ed9bb88d7c846edd235e5e222cbe3a990b694115c5fa66170e7a816`. The candidate is the exact programmed/externally-read image, SHA-256 `6f16d71310d75937b5f3961b1faae81eab3258a29371c8505d788c50c545e3bd`.

See `qemu-romless-post.json` for the boot-sector comparison, `stock-rom.json` and `candidate-rom.json` for QEMU observations, `stock-emu.log` and `candidate-emu.log` for controller checkpoints, and `stock-candidate-comparison.json` for the normalized differential report. The `*-qemu.log` files capture the capped BAR/PCI traffic. The result remains `INCONCLUSIVE` for physical HP POST: the model does not finish the stock Mylex mailbox request, does not emulate all 80303/QLogic behavior, and does not reproduce the HP BIOS/chipset.

## Reproduce

From repository root:

```sh
sh rtems/accele160/emulator/build.sh
python3 rtems/accele160/emulator/test_isa.py
python3 rtems/accele160/emulator/stock_loader_gate.py artifacts/current/accele160-spare-rom-20261025/restore-first-spare-stock-1MiB.bin
python3 rtems/accele160/emulator/candidate_scheduler_gate.py artifacts/current/accele160-spare-rom-20261025/native-rom-spare-prototype.bin
python3 rtems/accele160/emulator/qemu/test_pci_bar.py --qemu /Users/mit/Library/Caches/i960/qemu-6.2.0/build/qemu-system-x86_64
python3 rtems/accele160/emulator/qemu/test_romless_post.py --qemu /Users/mit/Library/Caches/i960/qemu-6.2.0/build/qemu-system-x86_64 --bios artifacts/current/accele160-bcv-gate-20261025/bios.bin --image artifacts/current/accele160-spare-rom-20261025/restore-first-spare-stock-1MiB.bin --seconds 8
```

The coupled commands are the two `test_option_rom_coupled.py` invocations used to generate this directory. Supply QEMU, interpreter, image, and experimental BIOS paths as above, plus `--seconds 5 --step-on-ack --allow-post-init-traffic`. The custom QEMU binary and source tree live in the user's cache; this directory preserves the compact test outputs, not the 900 MiB QEMU build tree.
