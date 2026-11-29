#!/bin/sh
# Build the iCE40HX4K-TQ144 bitstream. Needs yosys, nextpnr-ice40 and icepack
# (or the pip packages yowasp-yosys / yowasp-nextpnr-ice40, prefixing the commands with "yowasp-").
set -e
cd "$(dirname "$0")"
yosys -q -p "read_verilog ../rtl/flash_bridge.v ../rtl/flash_bridge_top_ice40.v; synth_ice40 -top flash_bridge_top_ice40 -json bridge.json"
nextpnr-ice40 --hx8k --package tq144:4k --json bridge.json --pcf bridge.pcf --freq 50 --asc bridge.asc
icepack bridge.asc bridge.bin
