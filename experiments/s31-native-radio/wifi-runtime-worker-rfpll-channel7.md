# D60 fixed channel 7 trial

Starting qualified D59.1 kernel 397929019182 and BSP 15d5aa9.
Apply wifi-runtime-worker-rfpll-channel7.dtso after the complete
D59.1 profile. The boolean esp,phy-rfpll-channel7-trial defaults off
and is refused unless both RFPLL frequency and MAC-on RX analog trials
are enabled. Other profiles still program channel 6, 2437 MHz, word
0189dddd. The new profile changes only the four SDM target bytes and
the corresponding frequency report, with the original masked-write,
readback, restart, route, fixed deadline and terminal-reset contract.

For the 40 MHz crystal and zero correction, the audited frequency plan
computes floor(2442 * 2^21 / 120) - 2^24 = 0x18b3333.
The SDM bytes are 31 66 66, with low three bits 3 in the final register
(and preserved high bits). The exact-worker model additionally exercises
the full D59.1 inverse with these values and an initial reg4 of 3b,
requiring an extra masked store with exact order. The profile validation
checks absence of each prerequisite and the unchanged dwell limit.

The W510 host reported its connected AP on channel 7, 2442 MHz without
rescanning or changing its configuration. This justifies selecting the
known channel for the future beacon trial. D60 does not arm DMA, add TX
or response-policy writes, or establish RF lock or receive a frame.

## Independent build and model

Both optimized and ASan/UBSan exact-worker models passed all 51
groups (102 PASS records), including the added channel-7 case and all
46 D59.1 joint cases. The offline frequency model (8 tests) and capture
decoder (13 tests) passed. Strict checkpatch 0 errors, warnings or
checks; RV32 XIP build warning-free. The decompiled DTB diff consists
only of the new boolean opt-in.

- xipImage SHA256: 0e96ff817c0259686c8bf86a91ae42accd4f1163b6cfcdaa118a72c5ab492d2e
- DTB SHA256: 2c7a5dca92ea0c361d84f8345b47af79eceef4a596e035aa2ee14e0b32b58d0c
- Candidate full flash SHA256: 1e2a006bf58ca874a3a6fdb2f88b7b6d84d2effe6d527508a68c2741938db117

## W510 D60 physical qualification (2026-12-05)

Baseline and candidate full digests matched.
The observed frequency marker reported channel 7, 2442 MHz,
word 18b3333, programmed=1, baseline=03, polls=1, first=07, last=07,
low_to_high=0, done=1, sdm_reads=4, sdm=31666623,
cap5=07, cap7=07, cap12=02, commands=56, route=00002004,
selector=0000f7ff, ana_observed=2900e448, ana_verified=2900e448.
The masked final SDM low bits were exactly 3. DONE-observed remains
distinct from a fresh calibration edge or measured lock.

The full guarded inverse again passed, including entry and final FE
00800a50 and PA zero, active FE 4080ca50 and PA 01017e00/00040000,
clock 001be7ff, CTRL 0005b000, base 00800000, all 69 checks, and
two active raw samples. Host return was zero; all previous physical
PASS markers including S31_MAC_ON_RX_PHYSICAL_PASS observed.

    S31_MAC_ON_RX outcome=restored stage=final commands=12 clocks=2 gates=2 pulses=2 samples=2 guard_checks=69 armed=0

No DMA, TX, ACK suppression, frame reception or association demonstrated.
Original flash rollback was verified over the full 16 MiB:
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.
Restored boot passed with both harts and eth0; UART free; FINAL_STATUS=0.
Private D60 evidence archive SHA256:
9a5ca5efc8138b5a4f469ac8f2bff209515eafefd877c6563c6b16fb3bd4de12.
All 14 evidence files independently verified after transfer.
Kernel checkpoint 2791dd898775.

Next: private D61 audit found corroborated read-only HAL getters for
trigger-flow state and RX endpoint words. Review safe read semantics and
qualify the additional observations without RX activation. Global
response inhibition, finite DMA shutdown and proof of lock/reception
remain open. No public PR yet.
