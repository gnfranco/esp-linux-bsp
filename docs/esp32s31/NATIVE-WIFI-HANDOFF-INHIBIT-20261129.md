# Physical LP and PAU reversible inhibit, restricted Linux runtime

Continuation of NATIVE-WIFI-HANDOFF-APERTURES-20261129.md.
Linux 6a280eb6668a573ca800963e771012748699403b.
New explicit default-off esp,modem-handoff-inhibit requires
handoff-observe and the full negative-control profile. No change
to default DT. Same exact board revision and already physically
qualified new windows. Admission only at boot, with root-owned
claims, PM veto, virgin exact LP_SYS/LP_PWR/PAU/PMU observations.
No LP wake or PAU start stimulus, no arbitrary register interface.

Sequence after allocating inert runtime model:
1. LP_SYS SYS_CTRL baseline 1fffc7f8, set LP_CORE_DISABLE bit0.
   Write only documented RW bits: bit0, bits11:2, bits28:21,
   bit31. Zero WT system reset, ETM flag clear, W1C flag and
   reserved/RO fields in write. Full readback and LP power
   state must match; no SW reset or wake command.
2. HP_REGDMA_CTRL baseline 1 -> 0 (gate clock) -> 2 (assert reset)
   as in pinned SDK pau_ll_enable_bus_clock(false).
   Verify after each write. No PAU aperture access while gated.
3. Double-check inhibited control/power/retention state before
   reporting success. LP remains power-on bit4 clear, both
   wake masks zero and PAU list head zero, PMU transitions off.
4. Keep these controls through Linux runtime. Admin handoff_status
   reports live validated state, explicitly grant=0.
5. On clean detach, after model IDLE disposal check: PAU clock
   enable (2 -> 3), deassert reset (3 -> 1), verify all PAU words
   return zero; clear LP disable using same safe mask. Verify
   exact original LP_SYS, LP_PWR, PAU and PMU observations.
   Any uncertainty after an attempted write latches fault and
   pins owner until reboot. No speculative corrective write.

This is a board-specific physical inhibit, not a proof of all
hardware re-arm behavior. Trusted image/firmware and absence of
other writers remain scoped assumptions; a no-vendor runtime
grant requires explicit checked integration, including shared
SAR/analog resources. Do not equate this with RF safety.
Existing grant callback still returns zero. No modem clock
acquisition, BB reset pulse, or vendor call.

Strict checkpatch 0/0/0, XIP/dtbs incremental build PASS.
Four existing lease selftests with ASan/UBSan PASS. No new
fault injection into real hardware; existing model faults
remain offline. Codex previously exhausted usage; direct
implementation and review in this round.

XIP 4245196 bytes SHA256
e400bcb6d6c9125f1b33879e69b3b038dd40ac7dc97b56c36b9247ea22a59042
DTB 11903 bytes SHA256
96bc73f19a833cf0fa4dbaf73941f8f3316819ab6ad851a2e378a49164614c85
delta b1f13cb5d25073016be7b73aee35a82ba0770ebef8b40893fc82dbec112a1ae0.

Physical board first snapshots exactly match aperture reference.
Boot at 0.847464s logged inhibited. PAU ctrl 00000002, PMU state
00802000, active/modem/sleep policy all zero; stable three runtime
samples. LP_SYS disable=1, LP power-on=0, PAU clock=0 reset=1.
Three independent handoff_status reads plus after CPU-only ABI
and immediately before unbind. Prior negative requests unchanged
(three EAGAIN, generation/attempted/verified all zero), 4 invalid
inputs refused. CPU-only ABI on both harts PASS. Suspend veto,
same boot ID, both HP harts, nine MMIO claims and two masked IRQs.
At 37.125678s exact inhibit restoration logged, about 36.3s held
across boot and runtime. All claims and sysfs attributes removed,
runtime rebind refused. No screened kernel faults. Candidate rc0.
Original two exact erase spans and all five flash slots restored
and verified, explicit original runtime reset PASS, UART free,
FINAL_STATUS=0, elapsed171.56s.
Orion s31-runtime-inhibit-20261129; replicated summary and
verified manifest at linvora-dev runtime-inhibit-01.
Archive SHA256:
0c167838601063149993dc86ac144c136ad2b5702335c5d13e074fb247a894cd.

Next grouped gate: use the measured inhibit with an explicitly
scoped trusted-firmware, no-vendor reservation contract; audit
remaining shared SAR/analog/autonomous writers. Add per-write
grant checks including PMU selector subwrites and BB reset
subwrites, separate partial-prefix quiet predicate, owner-owned
delayed expiry and teardown synchronization. Exercise an actual
bounded PREPARED-only runtime session and complete reverse
restoration. No RF entry until independent RF/callback contract.
