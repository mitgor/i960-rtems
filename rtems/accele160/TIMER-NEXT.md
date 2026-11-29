# Next AcceleRAID clock and STOP gates

> **Processor identity (2026-11-29):** the AcceleRAID 160 uses an Intel **80960RS** (package marked 960RS100), not an 80303. 80303 manuals cited here describe a sibling part; see [processor identity and register provenance](../../docs/hardware/PROCESSOR-IDENTITY.md) for which facts are cross-checked.

**Post-return two-task drain accepted, 2026-10-17:** The
[resident-workers gate](residentworkers/README.md) created a separate worker
after operation 13 returned, ran it with hardware timer ticks, and proved it
suspended itself before Init shut down the RTEMS instance. Two HALT/expiry
batches finished at ticks 22/300 with 2/280 worker IRQs; six full flash
reads, three stock inventories, page/stage/owner restoration and offline
replay passed. A sleep-based trial had previously stayed ACTIVE and needed a
recovery boot; that path was removed. This closes a **finite two-task drain**
gate, not general resident preemption or DMA. Next pin a host DMA buffer and
card descriptor to an explicit owner, run one bounded transfer, and prove
completion or timeout plus STOP/expiry drain before releasing either owner.
Keep network and Doom off this board until that boundary is accepted.

**Post-return RTEMS task accepted, 2026-10-17:** The
[resident-task gate](residenttask/README.md) started one RTEMS task from the
retained post-return timer ISR, then returned through that ISR to firmware
after HALT or the tick-300 deadline. Two accepted HALT/expiry batches passed
with independent task identity, progress, stack and ISR checks. Six complete
same-boot flash reads, three pre/mid/post stock inventories, owner/page/stage
restoration, replay and seven tamper checks passed. The old card remained
unbound; firmware was not written. This closes the **single-task callback-free
handoff** gate. It does not enforce a deadline if interrupts or RTEMS
scheduling stop. Next give DMA and any additional task explicit ownership,
then prove STOP/expiry drains all in-flight transfers and ISR continuations
before grant release. Do not move network or Doom onto this card yet.

**Callback-free RTEMS timer accepted, 2026-10-17:** The
[resident-clock gate](residentclock/README.md) ran an RTEMS 4.6.6 one-shot
timer callback at tick 20 after operation 13 returned and after host ENTER
in a stock-firmware frame. HALT ended at tick 21; no-host expiry ended at
tick 300. Four full same-boot flash reads, pre/post stock inventories, full
page/stage/owner restoration and replay/tamper checks passed. No firmware
write or old-card command occurred. This establishes RTEMS timer state after
the callback, **not RTEMS task dispatch**. Next establish an owned task
continuation after callback return; stop it on exact HALT or finite expiry,
drain ISR/task/DMA ownership before RAM release, then consider services.
An interrupt-disabled hang still defeats the timer deadline.

**Callback-free handoff accepted, 2026-10-17:** The [bare finite monitor](handoff/README.md)
returned from operation 13 in about 10.6 ms, then accepted host ENTER in a
stock-firmware interrupt frame. No-host expiry reached exactly 300 timer-1
ticks in 3.048 seconds; valid HALT stopped after four ticks in 88.5 ms, with
a wrong token left pending. Both paths restored priority, timer/vector/map/
mask and firmware stack. Four complete same-boot flash reads, independent
pre/post inventories, loader/stage/owner checks, offline replay and four
tamper checks passed. No flash write or old-card command occurred. This
closes the callback-return handoff gate, **not** the RTEMS resident-service
gate. Next place a bounded RTEMS controller under the same finite lease,
prove task/ISR/DMA quiescence and explicit RAM ownership before networking
or Doom. A permanently masked interrupt still defeats timer expiry; physical
recovery remains untested. Earlier status notes below are historical.

**Current 2026-10-17 status:** [bounded timer preemption](preempt/README.md)
and [STOP-ignoring worker containment](contain/README.md) have now passed on
the new card without another flash write. The controller can suspend two
workers that never poll STOP, retain their original ISR contexts, and return
through the stock callback after a 120-tick maximum lease. Four complete
post-batch flash reads and independent stock inventories passed. The
remaining gate is callback-free bounded residency or a truly independent
hardware recovery boundary; permanently masked interrupts and DMA/resource
cleanup are not solved. Earlier “next” statements below are historical.

**RTEMS hardware clock accepted, 2026-10-17:** See
[autoclock](autoclock/README.md). Hardware tick 5 woke the worker, and two
bounded no-host runs each reached 52 ticks while the worker ran at PC
priority 0. Both STOP and finite exit restored firmware/timer/vector state;
six full flash reads and independent stock inventories passed. This does not
yet prove unrestricted task preemption or a resident lease. Next test a
bounded interrupt-triggered task switch with exact context ownership, then
add an independent finite STOP/quiescence path before any network or Doom
service on this board.

**Bounded timer/owned ISR stack accepted, 2026-10-17:** A
[three-page RAM-only gate](../../artifacts/current/accele160-timer-20261017/README.md)
borrowed timer 1 and cached vector 18 under exact current-stock guards. It
received 8 fixed interrupts twice, rejected a stale STOP and acknowledged
valid STOP after 13 and 201 interrupts. The longer host sample was 1,253.04
IRQs/s with reload 10,000. Separate owned ISR and entry-stack pages were
used; firmware SP, vector/mask/map/timer, loader, stage and owner records
restored. Three independent pre/post inventories and four full guarded flash
reads matched. Cached F2 is occupied (`e0000ff0`) and was not borrowed.
**This bare interrupt proof does not yet clock RTEMS.** Next feed a bounded
RTEMS clock tick from the owned timer ISR, route STOP to task quiescence,
then mask, drain and restore the timer before returning. Measure task wakeup
and interrupt gap; do not claim resident/autonomous service until the
non-cooperating path and firmware-time accounting are addressed.

**RTEMS task STOP status, 2026-10-17:** The
[16-page RAM-only RTEMS lease](../../artifacts/current/accele160-rtems-lease-20261017/README.md)
now runs STOP polling in a worker task. A stale token remained pending;
the exact STOP returned ACK in 48.829 ms, while a missing STOP exited after
2,000,000 polls in 1.503 s. RTEMS deleted the worker, shut down, restored
firmware SP and returned through operation 13. Same-boot full flash reads,
the loader page, staging source and 512 allocator records passed. This is
cooperative task STOP, not independent deadline enforcement or preemption.
Next qualify a short timer/vector/owned-IRQ-stack run with exact stock-state
guards, finite card-side duration, STOP, drain, full restoration and post-call
audits. Do not give a non-cooperating RTEMS task indefinite hardware ownership.

**Owned-stack/STOP predecessor, 2026-10-17:** A [RAM-only two-page
probe](../../artifacts/current/accele160-lease-20261017/README.md) switched
from the firmware SP to an owned grant page, ran a worker, then restored the
firmware SP. A stale STOP stayed pending; the exact STOP returned ACK in
23.4 ms, while the no-host fixed poll budget returned TIME in 1.04 s.
Full flash, saved-page and owner audits passed without another firmware
write. This was cooperative payload polling, **not** an independent deadline
for arbitrary code or RTEMS task quiescence. The later RTEMS task gate above
established task-level STOP before timer/vector ownership.

**RAM-admission status, 2026-10-17:** Reusable operation 13 is now
[accepted on card](../../artifacts/current/accele160-ram-admit-20261017/README.md).
Two complete postboot and two post-call flash reads, two different RAM-only
image calls, six negative admissions, owner/page audits, STOP compatibility
and the earlier fixed RTEMS image all passed. It keeps operations 1–12 and
admits a trusted, contiguous, **returning** image through a manifest. It
does not yet give an unbounded RTEMS task a finite lease, owned stack,
autonomous clock or STOP quiescence. Those are the next RAM-only gates.

The accepted 2026-10-17 RTEMS image proves scheduling through synchronous `rtems_clock_tick()` calls only. Its fixed operation-9 admission and one-shot callback cannot run an arbitrary replacement image. Subsequent exact operations 10–12 established inventory, sideband STOP and guarded vector/mode observations, but have not given an RTEMS task a hardware clock or an arbitrary-image admission. Keep the earlier accepted images as rollback points.

A [reproducible stock-ROM literal scan](../../artifacts/current/accele160-rtems-20261017/timer-static.json) found no aligned direct `0xff000310` (timer-1 reload), `0xff000318` (timer-1 mode), `0xff008510` (interrupt configuration) or `0xff008528` (interrupt map 2) words in the expanded runtime or copied loader. It found one `0xff000314` (candidate timer-1 count) word and several pending/mask words. This narrow negative result is **not** a free-timer claim: the firmware may calculate register addresses, use a base register, or touch them via another processor or device path. The addresses come from the existing DAC960PG i960Rx timer experiment and need new-board confirmation against the [Intel 80303 developer's manual](https://www.bitsavers.org/components/intel/i960/80303/273353-001_Intel_80303_IO_Processor_Developers_Manual_May2000.pdf). That older profile is an implementation reference, not evidence that the AcceleRAID has the same vector table, clock rate, mask or pending state.

The next read-only image should save a bounded register/PRCB/vector inventory into its owned report, without changing timer, interrupt or cache controls. Verify the manual's read side effects first: the older profile explicitly avoided reading timer mode until count, reload, pending and mask were known idle, because a mode read clears terminal-count state. Pin exact new-card BDF, firmware and payload identities, repeat snapshots, compare all owner and flash audits, and restore the loader page. A zero register is observation, not ownership.

On 2026-10-17 the first observational gate was built as a fixed firmware
operation 10, preserving accepted operations 1–9. The [Intel 80303 manual](https://bitsavers.trailing-edge.com/components/intel/i960/273353-001_Intel_80303_IO_Processor_Developers_Manual_May2000.pdf)
confirms the TMRx read-clear side effect (18.1.1.1) and timer count/reload
addresses (18.1.2–18.1.3); the [i960 Jx manual](https://bitsavers.trailing-edge.com/components/intel/i960/272483-001_Intel_i960_Jx_Microprocessor_Users_Manual_Sep94.pdf)
identifies the PRCB, ISP and SSP registers. The fixed command reads only the
documented non-mode registers and stock-ROM PRCB words; it writes a bounded
report to the saved loader page and does not allocate grant memory. The
[candidate and current status](../../artifacts/current/accele160-inventory-20261017/README.md)
are recorded separately. Three live operation-10 calls returned normally;
two postboot and one post-call complete flash reads matched the candidate,
and all 512 allocator records plus the loader page restored. Timer-1
reload/count were `0/0`, pending was zero, and timer-1 was masked. Timer-0
count moved. The timer mode registers were deliberately not read, so this is
still an observation, not a timer-1 ownership grant. Two bytes at owner-page
offsets `0xaa0..0xaa1` changed with stock activity outside the allocator's
`0x2a0..0xa9f` count/owner arrays; the first host checker stopped there,
captured and restored the completed command, then two fresh runs passed with
the exact metadata boundary.

The [ROM/vector replay](../../artifacts/current/accele160-inventory-20261017/vector-static.json)
shows the live mapping field for timer 1 is zero (undefined vector 2), while
timer 0 maps to vector 130. Stock ROM vector 18 is blank, but ICON `0x6000`
enables vector caching and the live cached word at `0x04` is still unknown.
An external source is mapped to a zero ROM entry too, so the ROM alone is
not an ownership map. Before any timer write, capture that cached word and
the timer-1 mode read-clear state under a deliberately bounded command; do
not read the mode casually or treat a blank ROM word as a free vector.

After a stable inventory, qualify a short timer-1 experiment under a fresh exact image: refuse non-idle timer/vector/mask state, save every borrowed word, use an owned interrupt stack and complete context preservation, run a fixed small number of ticks, disable the source, drain the interrupt, restore original registers and verify them before RTEMS returns. Retain the grant and command on any uncertain completion; reboot recovery is required for an unreturned handler. Measure the actual clock against host time before choosing RTEMS tick frequency.

Independent STOP needs a control path that can operate while the command callback is pending. The current command companion serializes a single `dcmd_mutex` operation, so another normal mailbox command cannot be assumed to interrupt it. On 2026-10-17 the [operation-11 sideband proof](../../artifacts/current/accele160-stop-20261017/README.md) did this through the saved loader page: exact nonce/epoch admission, stale-token rejection, a card-visible READY and ACK, and a finite no-host deadline. The host wrote the STOP word while the direct command was pending. Exact STOP returned status 0 in a 21.9 ms host-observed cycle; no STOP returned stock status 2 after 10.26 s. Two full postboot reads and a post-call full read matched firmware, the loader page and PCI aperture restored, and all 512 owner records matched. This is a bounded callback proof, not RTEMS task quiescence, a physical DMA drain or an IRQ-context cancellation guarantee.

The [operation-12 card acceptance](../../artifacts/current/accele160-vector-20261017/README.md) has now read the live cached vectors and qualified the first TMR1 mode read. Cached vector 18 was `0xaaaaaaaa` while the stock ROM entry was zero; cached vector 130 was the active timer-0 handler `c0000418`. Two sets of timer-1 guards passed: count/reload `0/0`, pending bit clear, interrupt masked, mapping field zero. The first mode read returned `0`, so the timer was disabled and terminal-count status was clear in this run. All sampled state stayed unchanged. The prior sideband STOP still passed on the enlarged handler, including stale-token rejection and the no-host deadline. Six guarded full-flash reads matched. The handler tail now occupies the first 244 bytes of `f000..ffff`, so future page preflights must pin that code prefix rather than assuming the entire page is erased.

The accepted sideband STOP now reaches a bounded RTEMS worker through operation 13. Next reserve a vector and an owned interrupt stack under explicit stock-state checks. Vector 18 is not free simply because the ROM word is blank: its live cache word contains a sentinel, and timer 1 still maps to an undefined field zero. A short timer experiment must save every borrowed word, install an owned handler/stack with complete context preservation, run only a fixed tick budget, route valid sideband STOP to RTEMS task quiescence, disable and drain the timer, then restore cached vector, mapping, mask, timer and stack state and verify the page/owner records. Keep a card-side deadline and retain resources on uncertain completion. Use the reusable manifest-checked RAM admission layer before considering another one-off firmware revision; see [old/new bring-up differences](OLD-NEW-DIFFERENCES.md).

Only after timer + independent STOP restoration passes should the new-board network relay and web server be ported. Doom additionally needs a separately owned multi-megabyte arena; the 512 KiB grant does not satisfy its memory contract.
