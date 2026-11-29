# AcceleRAID 160 flash bridge: rev A design

**Status:** design proposal, 2026-11-11, answering `ACCELE160-FLASH-BRIDGE-PCB-BRIEF.md`. Nothing here has been built. The controller logic has been simulated (section 9) and placed and routed for the FPGA. `kicad/` holds a generated draft of the main board: schematic and a placed, **unrouted** PCB. It is for review only; final layout still waits on the bench measurements in section 11.

**Change from the first issue:** the controller is now an iCE40HX4K-TQ144 instead of a MachXO2. I could not obtain a trustworthy MachXO2 pin list, while the iCE40 has a library symbol and an open toolchain, which let the logic be built against the real pin assignment. It adds a 1.2 V regulator, a configuration flash and a 50 MHz oscillator. The bridge is powered before the PC, so the FPGA's configuration time does not affect the card.

## 1. What this package contains

| File | Content |
| --- | --- |
| `DESIGN.md` | This document: architecture, interlocks, truth table, timing and power budget, protocol, bring-up |
| `hw/netlist.csv` | Net-level connectivity (by signal name; pin numbers are bound in schematic capture from manufacturer symbols) |
| `hw/bom.csv` | Bill of materials with candidate part numbers |
| `rtl/flash_bridge.v` | Bridge controller: SPI loader, CRC-32 verify, arm/connect state machine, flash-command monitor and emulation, trace FIFO |
| `rtl/flash_bridge_top_ice40.v` | iCE40HX4K wrapper (50 MHz oscillator input, reset) |
| `fpga/` | Pin constraints (`bridge.pcf`) and `build.sh` for yosys + nextpnr |
| `kicad/` | KiCad draft of the main board: schematic, placed but unrouted PCB, Specctra export, generator scripts. See `kicad/README.md`. |
| `sim/` | Testbench and `run.sh`; models the interlock gates, bus switch, SW1, SRAM and a card |
| `host/bridgectl.py` | Linux `spidev` management client (load, readback, verify, arm, trace) |

## 2. Architecture decisions

Six decisions shape the board. Each one is a response to a requirement in the brief.

1. **The stock flash never leaves the card's bus.** The card's own E28F008S3 is moved onto a small "foot" board that sits on its original footprint, so every pin except CE# is wired to the card exactly as before. STOCK mode therefore has no switch, buffer or logic in the read path. Only CE# is steered.
2. **Mode selection is a mechanical switch in the CE# line.** SW1 (4PDT slide) routes the card's CE# either to the flash (STOCK) or leaves the flash deselected and lets the SRAM path answer (SRAM). A deselected flash ignores WE#, so the stock image cannot be modified in SRAM mode. STOCK works with the bridge unpowered, unprogrammed, or with the cable unplugged.
3. **The SRAM answers array reads itself.** Card address, data and CE# reach the SRAM through a FET bus switch (SN74CB3Q16211, near-zero delay, isolates when its supply is off). OE# passes one OR gate. The controller is not in the read path.
4. **One small FPGA does loading and observation.** An iCE40HX4K-TQ144 with its own configuration flash is powered with the bridge, well before the PC, so it is ready long before the PC leaves reset. It loads the SRAM over SPI, verifies it, arms the bridge, logs every card-side write, and can answer Intel command reads (ID, status).
5. **Safety does not depend on the FPGA being correct.** Three discrete gates, one switch pole and series resistors make it impossible for the controller to write the SRAM or fight the card's drivers while the card is connected (section 4).
6. **The host is a management computer only.** A four-wire SPI link through a digital isolator carries images and status. The bridge has its own 5 V input, so the image is held before the PC is switched on, and neither side can back-power the other. Any 3.3 V SPI host works; nothing is BeagleBone-specific, which sidesteps the AI versus AI-64 question.

```text
 AcceleRAID 160                 FOOT (on the TSOP-40 lands)                MAIN BOARD (bracket-mounted)
 flash lands ── A,DQ,OE#,WE#,RP#,RY/BY#,VCC,VPP ──┬── U1 stock flash
                                                  │        ▲ FLASH_CE#
                CE# ──────────────────────────────┼─ R7 ───┘
                                                  │ 50-way FFC
                                                  ▼
                          ┌──────────────── SW1 (STOCK / SRAM) ─────────────────┐
                          │ A: FLASH_CE# = CARD_CE# / held high                 │
                          │ B: SRAM CE#  = held high / card CE#                 │
                          │ C: ALLOW       D: MODE sense                        │
                          └─────────────────────────────────────────────────────┘
   card nets ── U3/U4 bus switch ── EA/ED ──┬── U2 SRAM 1 MiB × 8
                    ▲ SW_OE#                ├── series R ── U5 iCE40 ── U11 isolator ── J3 host SPI
   U6 NAND3(CARD_PG, CONNECT_REQ, ALLOW)    └── J4 logic-analyser header
   U7 NAND2(WE_REQ, SW_OE#)  → SRAM WE#
   U8 OR2(E_OE#, OVERRIDE)   → SRAM OE#
```

## 3. Modes

| Mode | How it is selected | What answers the card |
| --- | --- | --- |
| STOCK | SW1 = STOCK | The card's own flash, directly. Bus switch open, bridge electrically absent apart from the cable stub. |
| STOCK + monitor | SW1 = STOCK, JP1 fitted, host sends `MON_ON` | The flash. The bus switch closes so the controller and J4 can observe the bus; SRAM CE# is tied high by SW1-B. |
| SRAM | SW1 = SRAM, image loaded, verified and armed | The SRAM. Flash CE# is held high. |
| LOAD | SW1 = SRAM, card off (or bus switch open) | Nothing; the controller owns the SRAM bus. |

Loading is only possible with SW1 in the SRAM position, because in STOCK the SRAM chip-enable is hard-wired high. An armed image survives flipping SW1 to STOCK and back with the card off, which is what the stock-flash versus stock-bytes-in-SRAM A/B test needs.

**If SW1 is in SRAM and the bridge is unpowered or not armed, nothing drives the data bus.** Pull-ups on the foot make it read 0xFF, the READY LED is off, and the PC must not be powered. This is the "defined, observable" failure state; it is not a fallback. The fallback is SW1 = STOCK.

## 4. Hardware interlocks

| Interlock | Implementation | Guarantees |
| --- | --- | --- |
| Bus switch enable | `SW_OE# = NAND(CARD_PG, CONNECT_REQ, ALLOW)` in U6. `CONNECT_REQ` has a pull-down; `ALLOW` comes from SW1-C. | Card nets connect only when card VCC is in range, the controller has armed, and the switch position permits it. Unpowered or unconfigured controller means open switch. |
| SRAM write gate | `SRAM_WE# = NAND(WE_REQ, SW_OE#)` in U7. The card's WE# is never routed to the SRAM. | No SRAM write is possible while the card is connected, from either side. |
| SRAM output gate | `SRAM_OE# = OR(E_OE#, OVERRIDE)` in U8 | The controller can only turn SRAM outputs off, never on. |
| Series resistors | 330 Ω on every controller address/control pin, 220 Ω on data pins | A misbehaving controller cannot overpower card or SRAM drivers; worst case is about 15 mA per pin. |
| SRAM chip-enable clamp | SW1-B ties SRAM CE# to 3V3_B in STOCK | SRAM cannot drive the bus in STOCK, including with the monitor tap closed. |
| Flash deselect | SW1-A ties FLASH_CE# to VCC_CARD in SRAM | Flash cannot drive the bus or accept commands in SRAM mode. |
| Powered-off isolation | CB3Q bus switches (Ioff) between card and bridge; isolator between bridge and host | No back-powering in any combination of card, bridge and host power. |

The controller additionally refuses to leave the armed state while the card is powered, drops to FAULT if SW1 moves under power or if the switch is found closed without a request, and treats any 3V3_B brown-out as loss of the image.

## 5. Truth table

`Z` = not driven by that device. "card" = the card's own driver through the closed bus switch.

| State | Bus switch | FLASH_CE# | SRAM CE# | SRAM OE# | SRAM WE# | EA / ED driven by | Controller pins |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bridge unpowered, SW1 = STOCK | open (Ioff) | card CE# | n/a | n/a | n/a | nobody | unpowered |
| Bridge unpowered, SW1 = SRAM | open (Ioff) | high | n/a | n/a | n/a | nobody (DQ reads FF) | unpowered. **Do not power the PC.** |
| INVALID (after power-up) | open | per SW1 | high | high | high | nobody | Z |
| LOAD / CRC / VERIFIED | open | high | controller | controller | controller (LOAD only) | controller | driving through series R |
| ARMED, card off | open | high | pulled high | pulled high | high | nobody | Z |
| SERVE (armed, card on) | closed | high | card CE# | card OE# (or forced high by OVERRIDE) | forced high | card address; SRAM data (controller data during OVERRIDE reads) | Z, except data during OVERRIDE reads |
| STOCK, JP1 open | open | card CE# | tied high | pulled high | high | nobody | Z |
| STOCK + monitor | closed | card CE# | tied high | card OE# (SRAM deselected) | forced high | card address; flash data | all inputs |
| FAULT | open | per SW1 | per SW1 | high | high | nobody | Z |
| Card power lost while serving | opens within the detector delay | high | pulled high | pulled high | high | nobody | Z; state stays ARMED |

## 6. Electrical design

### 6.1 Flash footprint (to be confirmed on the card)

Datasheet facts retrieved for the 28F008S3-120 at 3.3 V: VPP may be 2.7 to 3.6 V **or 12 V**, with programming locked out below 1.5 V; RY/BY# is a push-pull output that stays high in standby and deep power-down; identifier codes are 0x89 (manufacturer) and 0xA6 (device); input capacitance is 8 pF maximum and output capacitance 12 pF maximum.

The pin table below is the standard 40-lead TSOP pinout the S3 family shares with the 28F008SA. **I could not confirm it pin by pin**: the datasheet figure did not survive text extraction, and only the signal groupings matched. Treat every row as "expected" until checked against the S3 PDF figure, the pin-1 mark and continuity on the card (brief section 4, deliverable 1).

| Pin | Signal | Pin | Signal | Pin | Signal | Pin | Signal |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | A19 | 11 | VPP | 21 | A3 | 31 | VCC |
| 2 | A18 | 12 | RP# | 22 | A2 | 32 | DQ4 |
| 3 | A17 | 13 | A11 | 23 | A1 | 33 | DQ5 |
| 4 | A16 | 14 | A10 | 24 | A0 | 34 | DQ6 |
| 5 | A15 | 15 | A9 | 25 | DQ0 | 35 | DQ7 |
| 6 | A14 | 16 | A8 | 26 | DQ1 | 36 | RY/BY# |
| 7 | A13 | 17 | A7 | 27 | DQ2 | 37 | OE# |
| 8 | A12 | 18 | A6 | 28 | DQ3 | 38 | WE# |
| 9 | CE# | 19 | A5 | 29 | GND | 39 | NC |
| 10 | VCC | 20 | A4 | 30 | GND | 40 | NC |

VPP goes from the card land to the flash pin and nowhere else. A 100 kΩ resistor on the foot feeds a test point so the level can be measured without putting a possible 12 V on the cable at low impedance.

### 6.2 Foot board and cable

- The foot carries U1, its decoupling, R7 (1 kΩ from CARD_CE# to FLASH_CE#), the DQ pull-ups, the VPP sense resistor and the FFC connector J1.
- R7 makes the flash follow the card's CE# whenever SW1-A is not actively driving FLASH_CE#, so an unplugged cable still boots stock (with roughly 10 ns extra CE# delay). In SRAM mode R7 loads the card's CE# driver with about 3.3 mA while CE# is low. Check that against the measured driver before fixing the value.
- FFC, 50 positions, 0.5 mm, 80 mm maximum: `1 GND, 2-5 A19..A16, 6 GND, 7-10 A15..A12, 11 GND, 12 CARD_CE#, 13 FLASH_CE#, 14-15 VCC, 16 GND, 17 VPP_SENSE, 18 GND, 19 RP#, 20 GND, 21-24 A11..A8, 25 GND, 26-29 A7..A4, 30 GND, 31-34 A3..A0, 35 GND, 36-39 DQ0..DQ3, 40 GND, 41-44 DQ4..DQ7, 45 GND, 46 RY/BY#, 47 OE#, 48 GND, 49 WE#, 50 GND`.
- **How the foot attaches to 0.5 mm-pitch lands is not decided.** Options are a flex or rigid-flex tail with exposed fingers, or a thin rigid board with edge plating; both need the mechanical survey (clearance around the footprint, neighbouring parts, slot height). If neither is feasible, U1 moves to the main board and the stock path gains the cable length; the netlist is otherwise unchanged.

### 6.3 Timing budget, SRAM path

Flash limits are the 28F008S3-120 figures at 3.3 V. Bridge figures use the 10 ns SRAM grade, about 0.25 ns per bus-switch pass, about 0.7 ns per cable pass and about 4 ns for the OR gate; confirm each against the final parts.

| Parameter | Flash limit | Bridge estimate | Notes |
| --- | --- | --- | --- |
| Address to data (tAVQV) | 120 ns max | about 12 ns | Even the 20 ns SRAM column passes |
| CE# to data (tELQV) | 120 ns max | about 12 ns | SW1 contact in series |
| OE# to data (tGLQV) | 50 ns max | about 13 ns | OR gate + SRAM tDOE |
| OE# high to Hi-Z (tGHQZ) | 20 ns max | 9 to 13 ns | Tightest margin; depends on SRAM tHZOE (4 to 8 ns across datasheet columns) |
| CE# high to Hi-Z (tEHQZ) | 55 ns max | about 5 ns | |
| Output hold (tOH) | 0 ns min | 2 ns min | |
| ID/status read via controller | 50 ns from OE# | about 30 ns | FPGA pin-to-pin plus 220 Ω into the card-side capacitance |
| Write pulse capture | 70 ns min pulse, 50 ns data setup | sampled every 20 ns | Controller clock period must stay below 50 ns |

Two known deviations from a real flash:
- The bridge is much **faster** than the flash. That satisfies every maximum; it would only matter if the card relies on slow turn-off, which the capture in bring-up step 5 will show.
- After a command write, the emulated state changes about 60 ns after WE# rises. The flash allows OE# immediately after WE# with data 50 ns later, so a read issued with zero recovery could see valid status up to about 40 ns later than from real silicon. Compare with captured card timing before relying on emulation.

STOCK path: the flash is on the card nets as before. The additions are the cable stub and one open bus-switch channel per line, roughly 12 to 20 pF and 0.7 ns of stub. Whether the card tolerates that is exactly what the first STOCK cold boot measures; unplugging the cable removes it entirely.

### 6.4 Power

- `VCC_CARD` powers U1 and the foot pull-ups only. It reaches the main board solely for SW1-A and the detector divider (under 50 µA).
- `3V3_B` comes from a 5 V input (USB-C, or the host header via JP2) through an LDO and powers everything else on the main board. Estimated load is below 100 mA; fit a shunt jumper and measure before sizing.
- U10 watches VCC_CARD (trip about 2.9 V) and is powered from 3V3_B, so its output is valid whenever the bridge is. The switch closes microseconds after card VCC is good. PCI reset is held for at least 100 ms after power-good, so the SRAM is on the bus before the first fetch, provided the i960 does not read flash earlier than that (open question, section 11).
- U9 resets the controller if 3V3_B sags, which forces INVALID and a reload. SRAM contents are never trusted across a bridge power event.
- The isolator's host side is powered by the host's own 3.3 V, so its outputs default high (CS# inactive) when the host is off, crashed or unplugged. An armed bridge keeps serving without the host.
- When nobody drives EA/ED (armed with the card off, or STOCK) the SRAM and FPGA inputs float. The draft has no bus hold on these lines; add 100 kΩ pull-down arrays if the measured idle current shows it matters.

### 6.5 Parts verified versus assumed

| Part | Verified from retrieved data | Still to verify |
| --- | --- | --- |
| SN74CB3Q16211 | Ioff partial-power-down support, two 12-bit banks with separate enables, about 4 pF off capacitance | Enable-to-on time versus the card's first fetch |
| IS61WV10248EDBLL | 2.4 to 3.6 V, 44-pin TSOP-II option, signal set | Pin numbers from the PDF drawing; which timing column applies to the exact order code; supply current |
| iCE40HX4K-TQ144 | Pin list from the KiCad library symbol; logic placed and routed with the board's pin assignment (29 % of logic cells, about 72 MHz against 50 MHz) | VPP_2V5 and PLL supply ties; I/O state during configuration against the 4.7 kΩ pull-downs on CONNECT_REQ, WE_REQ and OVERRIDE |
| 28F008S3 | Section 6.1 | Pin table |
| Supervisor, detector, isolator, LDO, SW1 | Nothing | Everything; these are generic choices listed as candidates |

## 7. Controller and protocol

### 7.1 States

```text
INVALID ──ENTER_LOAD──▶ LOAD ──START_CRC──▶ CRC ──done──▶ VERIFIED ──ARM (CRC == expected)──▶ ARMED
   ▲                      ▲                                  │  ▲                               │
   │                      └────────── ENTER_LOAD ────────────┘  └── DISARM (card off only) ─────┘
   └── CLEAR_FAULT ── FAULT ◀── SW1 moved with card powered, or bus switch closed without request
```

SERVE is ARMED with the bus switch actually closed. Card power loss leaves the state ARMED; the hardware opens and recloses the switch. Bridge power loss always returns to INVALID.

### 7.2 Image verification

1. Host writes 1 MiB over SPI, then reads all of it back and compares.
2. Controller scans the SRAM itself and computes CRC-32 (same polynomial as `zlib.crc32`), about 0.16 s.
3. Host writes the expected CRC and a 32-byte tag (the image's SHA-256) to the controller.
4. `ARM` is accepted only if the controller's own CRC equals the expected value. After that the SRAM write gate is closed in hardware.

SHA-256 is computed and logged by the host; the controller stores it as a label so a later `status` shows which image is armed. CRC-32 guards against transfer and SRAM faults, not against a deliberately wrong image.

### 7.3 SPI commands

Mode 0, MSB first, 4 MHz maximum, CS# framed. A 1 MiB load plus readback takes about 5 s at 4 MHz.

| Opcode | Frame | Meaning |
| --- | --- | --- |
| `01` | `01` then read 56 bytes | Status block (below) |
| `02` | `02 A2 A1 A0 data...` | Write SRAM, auto-increment. LOAD only. |
| `03` | `03 A2 A1 A0 00` then read | Read SRAM, auto-increment. LOAD or VERIFIED. |
| `04` | `04 nn` | `01` ENTER_LOAD, `02` START_CRC, `03` ARM, `04` DISARM, `05` CLEAR_TRACE, `06` MON_ON, `07` MON_OFF, `08` CLEAR_FAULT, `09` clear command-error |
| `05` | `05 c3 c2 c1 c0` | Expected CRC-32 |
| `06` | `06` then read 8 bytes per entry | Pop trace entries (all zero = empty) |
| `07` | `07 cfg` | bit 0 = command emulation on, bit 1 = report program/erase as successful |
| `08` | `08` + 32 bytes | Image tag |

Status block: `0` ID 0xB1; `1` bridge state (bits 2:0) and command state (bits 6:4); `2` flags (bit 0 SW1 = SRAM, 1 ALLOW, 2 card power good, 3 connected, 4 CRC valid, 5 CRC matches expected, 6 trace overflow, 7 monitor on); `3` fault (low nibble) and last command error (high nibble); `4-7` computed CRC; `8-11` expected CRC; `12-13` trace entries waiting; `14` config; `15` emulated status register; `16-19` card reads since power-good; `20-23` card writes; `24-55` tag.

Trace entry, 64 bits: type (4), address (20), data (8), timestamp (32, units of about 1.2 µs). Types: 1 card write, 2 RP# low, 3 RP# high, 4 card power good, 5 card power lost, 6 first read after reset or power-up (records the address and time of the first fetch). 512 entries; overflow sets a flag and drops new entries. Logging is off the read path.

### 7.4 Flash command handling

Every card-side write strobe is logged in all connected modes, including STOCK + monitor, which is how stock and candidate boots get compared.

With emulation **off** (default), SRAM mode is a pure read-only array and commands are only logged. This is the brief's first milestone.

With emulation **on**, the controller tracks the Intel command interface: `FF` read array, `90` read identifier (returns 89 / A6, lock bits 00), `70` read status, `50` clear status, `40`/`10` program, `20`+`D0` erase, `60` lock-bit commands, `B0` suspend. No program or erase is performed: the status register reports "VPP low" plus the matching error bit (0x98 / 0xA8), or 0x80 if the "report success" bit is set. RP# low returns to read-array. RY/BY# is not emulated; it comes from the idle stock flash and stays high, which matches a flash that is never busy.

## 8. Mechanics

- Main board on a spare slot bracket or standoff, about 60 × 80 mm, with SW1, the LEDs, J3 and the 5 V input reachable with the case closed. Nothing heavy hangs from the foot.
- The foot is the only part attached to the card. Strain-relieve the FFC to the card edge.
- Silkscreen: pin 1 on every connector on both sides, SW1 positions, a write-on field for card identity. Label the removed flash and the foot with the same identity; first-spare and second-spare stock chips must never be swapped.
- J4 (2 × 20, 0.1 inch) carries EA, ED, E_OE#, card CE#, WE#, RP#, RY/BY#, SW_OE# and six grounds on the bridge side of the switch. It is live in SRAM mode and in STOCK + monitor.

## 9. What has been checked in simulation

`sim/run.sh` (Icarus Verilog) passes all checks at 16 KiB with a full SPI load, and at the real 1 MiB size with the full CRC scan:

- SPI load, full SPI readback, CRC-32 equal to `zlib.crc32` of the same image
- ARM refused when not verified or when the expected CRC is wrong
- No SRAM write strobe from SPI once armed, and none from card writes in any mode
- Switch closes on card power-good, opens on loss, state stays ARMED, reads resume
- 400 pseudo-random card reads plus the top address return image bytes
- Command emulation: ID 89/A6, status 80, program reports 98, erase reports A8, `FF` and RP# return to array, SRAM unchanged
- Trace order: power-good, RP# low, RP# high, first read, writes
- SW1 moved under power gives FAULT and an open switch; LOAD refused in STOCK; monitor needs JP1

The simulation models series resistors as wires and uses idealised timing. It says nothing about signal integrity, real FPGA delays or LUT fit.

## 10. Bring-up (maps to the brief's acceptance plan)

1. **Bench, no PCB.** Complete the 40-pin table with measured voltages. Scope VPP, RP#, CE#, OE#, WE#, RY/BY# from PC power-on on the known-good stock card. Record time from card VCC good to first CE#. *Stop if* VPP is ever above 3.6 V on a pin other than 11, if the pinout differs from section 6.1, or if the first fetch comes sooner than a few milliseconds after VCC good.
2. **Schematic review** against `hw/netlist.csv`, section 4 and section 5. Synthesise the RTL and confirm fit and pin-to-pin delays.
3. **Bare main board.** Shorts, rails, current. Program the FPGA. With no cable: `load`, `arm`, check LEDs. Probe SW_OE# while toggling a bench supply on the VCC_CARD pin. Confirm U3/U4 A-side pins stay high-impedance with 3V3_B off and 3.3 V applied to them, and the reverse.
4. **Fixture.** Drive the FFC from a pattern generator at flash timing: compare every byte in SRAM mode, exercise WE#, RP#, brown-outs on each rail, SW1 in both positions. Look for bus fights on a scope with a current probe on 3V3_B.
5. **First card insertion, recoverable spare, stock bytes only.** (a) Foot only, cable unplugged: cold boot, POST beep, Linux, PCI ID, full flash read. (b) Cable in, SW1 = STOCK. (c) STOCK + monitor: save the trace as the stock reference. (d) Same stock image loaded into SRAM, SW1 = SRAM, emulation off: cold boot. *Stop* at the first step that fails and compare traces; do not proceed to an experimental image.
6. **Experimental image.** Only after repeated passes of 5(d). Load the failed image, capture the trace and J4 from power-on, compare with 5(c).
7. **Recovery proof.** Power down, SW1 = STOCK, cold boot, full flash read, SHA-256 unchanged.

Log card identity, BIOS settings, slot, image SHA-256, board and RTL revision, and the `status` and `trace` output for every run.

## 11. Blocked on measurement or decision

| Item | Why it blocks layout |
| --- | --- |
| Confirmed S3 pin table and voltages, especially VPP level | Foot pad assignment; whether VPP is 3.3 V or 12 V on this card |
| First flash access relative to card VCC good | Whether closing the switch on power-good is early enough |
| Whether boot issues any flash writes | Whether emulation is needed at all for the stock-bytes test |
| Card CE#/address driver strength and edge rates | R7 value, acceptable cable length |
| Clearance around the footprint and in the Z400 slot | Foot construction, connector choice, whether U1 can sit on the foot |
| Host choice | Only affects the J3 cable; any 3.3 V SPI master works |

## 12. Sources

- [SN74CB3Q16211 product page and datasheet, Texas Instruments](https://www.ti.com/product/SN74CB3Q16211)
- [Intel 28F004S3/008S3/016S3 datasheet (order 290598)](https://static.datasheets.com/doc/29806601-intel-pa28f004s3-150-ds.pdf)
- [Intel AB-64, byte-wide FlashFile pinout comparison](https://peertje.daanberg.net/drivers/intel/download.intel.com/design/archives/flash/docs/29218302.pdf)
- [ISSI IS61/64WV10248EDBLL datasheet copy](https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2304140030_ISSI-Integrated-Silicon-Solution-IS61WV10248EDBLL-10BLI_C1349225.pdf)
- KiCad 7 symbol library (`FPGA_Lattice:ICE40HX4K-TQ144`) for the FPGA pin list
