# D85 — MAC/BB enable bit28 source contract (2026-12-08 UTC)

## Evidence and scope

Directed offline Codex audit rc=0. Kernel D78-B 49a9d9cbd178,
BSP D84 5f546bf91655, pinned SDK 08e0d30a74ad0bfd5a34933142b80f45619ee410.
Receiving D82 ELF SHA-256
e0c28af7a4f3c3a441d3fd0f6e9bbe2e20ccfdfdfce09ffc1b9960a2cbc39a17;
matched archived ECO0 ROM SHA-256
a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87.
Three physical ROM capture ranges matched again. The 42-byte
helper itself is sourced from the authenticated local archive,
not a new physical capture.
Private audit log SHA-256
8cdda3753fc15141ed0c2b2513dafcfa5ccf32e9d1342fc2361593c1b0efc58b.

## Proven writer, not proven independent bit semantics

- S31 dispatch 2f8013d0 -> phy_mac_enable_bb at 2f827836.
  Three aligned RMWs of 20109c18, fresh load before each:
  set bit28 (store 2f827844), clear bit1 (2f82784e),
  set bit1 (2f82785a). No wait/poll/ownership/inverse.
  If bit1 was already clear, no falling edge is produced.
- ROM phy_reg_init tail at 2f823f46 follows 11 calls,
  including IQ/AGC/BB/watchdog, PA-on/power control and
  antenna/filter setup. Linked calls at 40012d58 (RX-table
  init), 4001100e (BB init), 2f0037de (conditional wake).
  Cold calls then reach phy_bb_agc_reg_update OR 3800.
  This establishes cold ordering, not a late isolated bit28
  transition from native zero with all other gates unchanged.
- Direct linked calls at 4001339a/40013442/400134f0 in
  phy_cal_param_track after bit1 clear and gain/channel work.
  Two branches include Wi-Fi/BT TX-calibration lifecycle.
  No evidence of first bit28 set under TX-disabled late RX.
  Do not introduce tracking, PBUS, TX or RF writes.
- Separate phy_wifi_enable_set at 2f828220 controls only
  bit1 in Wi-Fi adapter/ordinary RX power lifecycle.
  Retention/close and calibration paths preserve bit28.
  Other writers: ROM BB bandwidth bits2/3, BB init OR 800,
  AGC update OR 3800. No explicit bit28 clear found.
  S31 modem_syscon_reg.h:572 declares whole-word RW/reset0;
  no per-bit meaning, reset-domain or safe live inverse.

This resolves the named source writer that D75/D76 lacked.
It does not prove bit28 function independently or the need
for bit28 versus the missing gain/clock/lifecycle conditions.

## Native decision — NO-GO

D75 validated guarded 0 -> 2 -> 0 with MAC disabled before
set and verified disabled before inverse, same-generation
prepared lease, runtime clock/RF power checks, FE released,
zero reset, sampled TX isolation and local deadline.
D78-B zero valid BRX/MPDU, no DMA frame. D76 observed
10003802 pre-promisc and a live sample, incomplete bracket.

The exact S31 vendor writer does not establish:
1. First bit28 set at late D75 edge, with 3800 clear.
2. Sufficiency of current TX-isolation guards during transition.
3. Safe bit28 clear / inverse after MAC disable.

No new MMIO/native patch or flash test. Terminal reset
containment is not proof of inverse. Do not copy 10003800,
bit28, or vendor tracking sequence.

## Next evidence gate

An existing independently qualified non-halting,
address-filtered write trace of normal reference lifecycle
would distinguish bring-up/retained state from active RX or
teardown transitions (PC, address, value, order, MAC RX,
clocks and existing reset). It must not add MMIO reads,
change the RF sequence, halt execution or create TX.
No such qualified facility was identified. Even this trace
would establish lifecycle only; independent transition
isolation and inverse would still require evidence. Repeating
D76 snapshots is not discriminating. No live reference
experiment justified in the reviewed evidence.

Original flash/runtime restored, UART free as checked after
D82-C; no new board access beyond host-side status checks.
No native beacon, RFPLL lock, functional Wi-Fi PASS,
proprietary binaries or upstream PR.
