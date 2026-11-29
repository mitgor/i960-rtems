# Failed-spare reset-selector sweep, 2026-10-25

This is an offline replay of the **exact 1 MiB image flashed to the spare that
prevented host POST**. Its SHA-256 is
`6f16d71310d75937b5f3961b1faae81eab3258a29371c8505d788c50c545e3bd`.
No card was installed, accessed, or programmed for this experiment.

The [sweep result](board-id-sweep.json) covers every possible low-five-bit
initial response at `0xe0400000`. In the exploratory i960 model, 30 of 32
values reach the candidate's RTEMS worker PASS report and park at
`0xc0010030` within 3 million instructions. Selectors 8 and 9 remain in the
stock reset block at `0xfeffc26c` at that budget. The corresponding
[stock-8](stock-board-id-8.log) and [stock-9](stock-board-id-9.log) replays
also stop at that address and budget. A separate 100-million-instruction
candidate replay with selector 8 still stopped there.

Disassembly shows that `0xfeffc26c` is a decrementing delay in the reset
routine, not an instruction fault. For selectors 8 and 9, stock reset enters
`0xfeffd670`, toggles `0xe0300000`, and waits for bit 0 in the RAM word at
`0x1694` before continuing. The emulator does not implement the hardware
side effect that would satisfy this polling loop. Selector 11 follows a
different reset path. The original card returned selector `0x0b` in two
**post-boot** RAM calls; its power-on value and the failed spare's value were
not measured. The sweep therefore does not identify the physical POST fault
or establish that any candidate would boot on hardware.

The existing coupled SeaBIOS test also passed with both exact spare images
under exploratory selector 11. It executed their identical x86 option ROM,
but logged **zero BAR accesses** for either image. Thus this bounded QEMU
test still does not exercise the controller/host interaction that apparently
prevented the physical PC from reaching its beep.
The subsequent [Mylex callback investigation](../accele160-bcv-gate-20261025/README.md)
corrected that test's entry check: `0xc0003` belonged to VGA; Mylex ran at
`0xcb003` but returned early because SeaBIOS supplied PCI BDF zero.

Reproduce on the Linux x86-64 emulator host after `sh build.sh`:

```sh
python3 board_id_sweep.py \
  --emulator build/accele160-emu \
  --image /path/to/exact-failed-spare-candidate.bin \
  --output board-id-sweep.json
```

The script rejects an image with any other SHA-256. `board-id` is an
exploratory **reset-time** override; it is not a measured card setting. The
interpreter still has unmodeled peripheral behavior and no completed host
POST or Linux mailbox replay. These results do not clear another flash.
