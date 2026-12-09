# D90-A — integrated RX lifecycle and first gate ordering (2026-12-09 UTC)

Kernel 14e3401056b7b9be0332a72f280b6a3699ce7dd5; BSP
5583f9714c205ecc17afa1cc39cfd96540a58085; SDK
08e0d30a74ad0bfd5a34933142b80f45619ee410. Local and GitHub
branch heads identical before audit. Tracked worktrees clean.
W510 online, UART fuser rc=1, managed channel 7; historical D88
full flash digest and restored-runtime records PASS. No board
access or flash change in D90-A. Codex read-only integrated
audit exit 0. Private receiving D82 ELF SHA256
e0c28af7a4f3c3a441d3fd0f6e9bbe2e20ccfdfdfce09ffc1b9960a2cbc39a17
preserved in d86-trace-contract/d82-receiving.private.elf;
current SDK build ELF is a different cold trace build, not D82.
Matched ECO0 ROM archive SHA256
a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87.
Independent symbol/call inspection agrees with the audit.
No raw proprietary artifacts or private captures published.

## Ordered dependency comparison

| Dependency | Native status and qualification | Receiving reference |
|---|---|---|
| Power / clock | D71–73 route/gate transitions and RC_SLOW activity physically qualified, actual consumer delivery unknown | clock ownership before PHY / MAC lifecycle |
| RF tuning | analog operations and FE release implemented, function unvalidated, LOCK_UNKNOWN | receiver accepts channel-7 beacons |
| Gain / AGC / DC / IQ | uniform 79-entry bootstrap and AGC gate/pulse qualified as operations only; calibrated writer absent | bootstrap, then two calibrated gain tables; D82 RAM indices 75/71 and generation marker |
| BB digital | partial ROM register-init and 14/15 AGC leaf stores; whole ordered init absent | two register-init and AGC-update passes |
| BB/MAC gate | late bit1 0/2/0 physically qualified, early sequence absent | bit11 writer before bit28 set and bit1 clear/set; full OR3800 after |
| MAC RX | reload, policy and enable/disable qualified as control transitions; delivery unknown | separate internal MAC initialization / enable, not dated by promiscuous API alone |
| DMA | CPU coherent allocation, publication and sampled full-span unchanged; device access/fetch unknown | finite linked descriptor list, real frame delivery |

D82 did not need association, active scan or stored calibration.
This does not prove that the calibration or TX-clock paths used by
the vendor are safe for the native RX-only experiment.

## Early BB/MAC gate: exact source ordering

The pinned D82 ELF phy_rx_table_init calls phy_reg_init at
40012d58 and phy_bb_agc_reg_update at 40012d60 after its
79-entry bootstrap loop. The ROM phy_reg_init invokes eleven
helpers before tail-calling phy_mac_enable_bb. Independently
confirmed phy_bb_reg_init writes 20109c18 OR 800 at 2f827aca
before that tail. The gate helper sets bit28 then clears/sets
bit1 using fresh RMWs. Only afterward does the AGC leaf OR 3800.
Thus bit28 first source-ordered set is not from BB_CFG=0.
Back in phy_bb_init, the saturation and calibrated writer
path precedes another phy_reg_init and AGC update at
4001100e/40011016, followed by phy_reg_update_new, AGC enable
and channel setup. Calibrated gain is not a software prerequisite
for the first gate call, but prior BB programming is present.
Wake/tracking paths have other preceding gain/clock/TX actions.
No isolated late bit28 SET/inverse contract established.

Native s31_worker_rx_bootstrap ends its static table and register
stores before s31_worker_rx_dma_trial. D75 toggles bit1 much later
in s31_worker_mac_rx_window_trial after AGC activation / FE release
and LP route. Treat an early masked transaction and its required
preceding BB state as a coupled candidate, not a late word copy.

## Reset and TX gate: NO-GO

s31_wifi_bb_reset pulses RST_WIFIBB[8] with APB-only clocks
before enabling main BB gates. The prepared journal skips reset
on drop. RST_WIFIMAC[9] is separate in the SDK; reset field
readback and whole-register reset defaults do not prove reset
fanout of WIFI_BB_CFG or its downstream effects. No qualified
live reset/rollback or proof of transient TX isolation, DMA
quiescence or preservation of clamps. Do not insert this reset
in the worker or move the bit28 write. The next source step
is reset-domain/first-consumer closure for bit11, bit28 and
bits12–13 with native prerequisites and a bounded local inverse.
D87 trace remains NO-GO. Do not repeat endpoint snapshots.

A second candidate from the integrated audit is the descriptor
size/length reduction in wDev_Rxbuf_Init after allocation. The
original D46 geometry used the intermediate allocation size.
A separate D90-B focused audit checks the actual receiving branch
and publication before selecting a safe geometry correction.

No native beacon, no kernel changes, no build or physical
experiment in D90-A, no upstream PR.
