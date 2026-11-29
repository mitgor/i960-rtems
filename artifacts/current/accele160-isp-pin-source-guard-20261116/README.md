# Exploratory ISP pin source guard, 2026-11-16

The older [stock routing probe](../accele160-isp-bus-reset-20261115/stock-routing-setup-probe.txt) recorded channel mask `0x00000001` and stock PIRSR `0x0e`, yet the exploratory router delivered vector `0x42` when the harness manually requested pin 2. That was a model artifact: the router treated a pending channel-0 QLogic ISR as an assertion on every pin 0–3.

The opt-in router now requires the source-mask bit for the requested pin. With the same stock setup, the [negative control](negative.txt) shows no routed vector on pins 1–3; pin 0 also stays unrouted because stock PIRSR clears bit 0. The [positive counterfactual](positive.txt) sets PIRSR bit 0 only in the offline model, delivers vector `0x42` on pin 0, and advances the response consumer from 0 to 1. The [i960 traces](negative-emu.log) and [positive trace](positive-emu.log) preserve register state and handler entry.

This narrows one synthetic interrupt source assumption. It does not establish physical board wiring or explain why stock firmware writes PIRSR `0x0e`. The ISP responses remain synthetic INCOMPLETE/no-device entries; neither trace is evidence of physical-card startup or flash readiness.
