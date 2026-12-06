# D69 — native MAC RX COEX clock trial

Date: 2026-12-06. Baseline kernel a590439de8f98ef2b1bdb1f4ecec67290112f423,
BSP 39bb61e8d969d2a126e8149b3385d66845691ef9 (D68-C).

## Discriminant

The D68-C IDF receiver demonstrated a validated channel-7 Beacon and
reported MODEM_LPCON_CLK_CONF = 0x7, whereas D68 native RX reported 0x4
with no DMA evidence. The exact S31 SDK's modem_clock_impl.c lists
COEXIST in WIFI_CLOCK_DEPS, and modem_lpcon_ll_enable_coex_clock
sets bit 1. See wifi-idf-rx-reference-d68c.md for the source hashes.
D69 independently tests COEX bit 1 at 0x2010f018, not WIFIPWR bit 0.
The experiment does not copy the IDF vector or infer RFPLL lock.

## Implementation and safety

Default-off opt-in esp,phy-mac-on-rx-coex-clock-trial follows the
existing D68 snapshot -> D67 sniffer -> D66 release -> full window
profile chain. Reuse the mapped LPCON page. Require a complete PRE
sample, a successful full window guard/descriptor check, and sufficient
time for the bounded RX operation. Acquire immediately after verified
FE-release and before the MAC RX arm. Require 0x4 and paired readback
with the same owner, lease, clock, RF-power, deadline and disabled-MAC
guards. Change bit 1 only: 0x4 -> 0x6. The PREPARED hardware guard
allows 0x6 only for the published verified edge, while independent
live checks protect the transition itself.

The existing 200 ms RX window and D67 sniffer policy remain unchanged.
POST_RX and POST_WINDOW require valid full snapshots with LPCON 0x6.
Only after confirmed MAC RX disable, restore bit 1 (0x6 -> 0x4), verify
paired readback, then restore FE, sniffer, and RX analog controls by
the existing inverse. If a set or later pre-arm guard fails, recover
the bit only with independent valid live guards and verified disabled
MAC. An uncertain RX disable or unsafe/inconclusive inverse uses the
existing terminal pinned owner/DMA fail-stop; no speculative MMIO or
unpin is added. A dropped set which reads back 0x4 is not a successful
experiment. No DAC/WIFIPWR/BT setting, PLL or analog change added.
No association, active scan, TX or probe request is added.

validate_d69.py composes D68/D67 validation with exact COEX edges,
timestamps and placement, 0x4/0x6/0x6 snapshots and no other vector
differences, then reports DMA frame evidence independently. A clock
PASS is not a Beacon PASS.

## Software qualification

- Kernel and BSP diff --check; strict checkpatch: zero errors, warnings,
  or checks.
- Full worker host suite: 58 groups each optimized and ASan/UBSan,
  116 MODEL_PASS markers; both return cleanly.
- Extracted D68/D69 control-flow model: 8 legacy + 17 COEX cases,
  both optimized and sanitizer variants pass. Covers missing
  prerequisites, PRE drift, dropped set, readback failure, inverse
  failure, deadline before/within RX, ownership/power loss, uncertain
  disable, invalid snapshot, foreign bit, late refusal and success.
- D65 through D69 parser synthetic tests pass, including wrong edge
  value/order/timestamp, incomplete rollback, vector drift and missing
  or duplicate records; parser keeps raw-candidate distinct.
- RV32 XIP build reuses wifi-reserve-kbuild-01, -j3.
  xipImage SHA-256:
  2f09264d0d50560fadcd35d7d79dc22b989f08f328ee62f6fe47db185c777439.
- Overlay applied to D68 bench DTB; sorted DTS diff adds exactly the
  D69 opt-in property.
- Codex CLI initial 300s session produced code and tests, then timed
  out; focused 90s resume also timed out without a final verdict.
  Reviewer fixed host extraction and style, reviewed transition
  guards, and ran independent full QA. No final Codex verdict claimed.

## Physical candidate

Linvora: runtime-worker-coex-69 under wifi-first-20261127.
W510: qualification-20261204/d69.
D68 kernel span SHA-256 93e508f5ed54dbc90db85ef94e64a6551bc700fcb473ef837c91db5ba46302cb;
D69 kernel span 8e445ecf35872c2ba5311172138c8c74ed1d2b269b899520009616564aafb324.
D69 candidate-full SHA-256 6c77b488471d32645fb082d5943f4cdc4de55f889015b93d77733201dfcb5702.
Package (96,146 bytes) SHA-256
0182b1e8eaa338ec3831f3cfdbcdcaac1ea7ad7430b69e5989aaf6010abc2b8a.
W510 independently reconstructed BSDIFF40 delta over D68, verified all
file manifest checks, backup and full candidate digest before bench.
The D68 monitor and guarded full-flash restore procedures are reused.

## Physical qualification (W510, 2026-12-06)

Kernel commit 5977fbce4d08c91f921161f0135dbe39b58f31ee.
The board verified the complete original and candidate digests before
running the candidate. A single terminal worker attempt returned 0.
The clock trial and prior RX/analog/safety validators all passed.

| Check | Result |
|---|---|
| Channel / independent witness | 7 (2442 MHz), 2,992 beacons, 0 kernel drops |
| PRE LPCON | 0x00000004 |
| Verified COEX set | 0x00000004 -> 0x00000006, disabled MAC ctrl 0x0005b000 |
| POST_RX LPCON | 0x00000006 |
| POST_WINDOW LPCON | 0x00000006 |
| Verified COEX inverse | 0x00000006 -> 0x00000004, disabled MAC ctrl 0x0005b000 |
| Snapshot validity | 51/51, LOCK_UNKNOWN |
| Worker hold / elapsed | 200000 / 259282 us |
| POST_RX to POST_WINDOW | 220883062 ns |
| Verified gate set to inverse | 327672437 ns |
| DMA control / buffer change | 0 / 0 |
| RX disable / analog inverse / pin | 1 / 1 / 1 |
| Clock trial | S31_COEX_CLOCK_PHYSICAL_PASS; D69_CLOCK_TRANSITION_ROLLBACK_PASS |
| Native frame | D69_FRAME_EVIDENCE no-frame-evidence |
| Original flash / runtime | RESTORE_FULL_16MIB_DIGEST_PASS; RESTORED_RUNTIME_PASS |
| UART / monitor | UART_FREE; managed link preserved; monitor removed |
| Final | FINAL_STATUS=0; bench-exit-status=0 |

The 17-word PRE vector is exactly the D68 native vector. Both active
vectors differ from PRE only in LPCON bit 1. This is the intended
discriminant; no other sampled register changed. PRE/POST_RX/POST_WINDOW
timestamps (ns): 100263609937, 100630609875, 100851492937.
The clock verifies at 100563556250 and 100891228687 ns. These timestamps
are from the worker clock, not the deferred printk timestamps.

Original 16 MiB flash SHA-256:
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.
Private W510 evidence archive SHA-256:
b2c6e668f171dc9e93eb4f6cb00b812a6ab1ed50dc235abc65b3ff643c3ba581.
All 24 evidence manifest files were reverified on Linvora-dev and the
D69 parser was independently rerun on terminal-dmesg.log, yielding
D69_CLOCK_TRANSITION_ROLLBACK_PASS and D69_FRAME_EVIDENCE no-frame-evidence.
Raw capture, network identity and binary artifacts remain private.

## Interpretation and D70

Enabling COEX alone at this placement is insufficient to receive a
native frame. It is not proof that COEX is irrelevant; the SDK may
require it earlier in the lifecycle or jointly with other dependencies.
Do not enable both gates in the next discriminant.

Additional S31 SDK audit: modem_clock_select_lp_clock_source in
components/esp_hw_support/modem/modem_clock.c (PERIPH_WIFI_MODULE)
selects the Wi-Fi LP source, sets its divider, then calls
modem_clock_hal_enable_wifipwr_clock(true). The corresponding deselect
path disables the gate. The S31 HAL calls the exact LPCON bit-0 helper
with reference counting. Official source SHA-256s:
- modem_clock.c: f6cd061416a1356a7ca3cadb84ad9d8c137971cd9c167a74507ecd57d80f7edd
- esp32s31/modem_clock_hal.c: 53c1f8c25b86cbb8eff5d06633615dde605763310fa97bcd3261e9bd84cce56e

This is concrete lifecycle evidence for WIFIPWR, distinct from the COEX
WIFI_CLOCK_DEPS path. The source-selector/divisor at 0x2010f00c
(MODEM_LPCON_WIFI_LP_CLK_CONF_REG, bits 0..3 selector and [15:4]
divisor) was not included in the D68/D68-C vector. Do not assume it
has the same or a usable value in both operating environments. Recover
a measured value from existing evidence if available; otherwise make
a narrowly scoped read-only differential of this register during
proven IDF RX and guarded native PRE/RX. Only if the source route is
qualified, test WIFIPWR bit 0 alone (0x4 -> 0x5 -> 0x4), with COEX
off, the established disable-first inverse and independent witness.
If route differs, separate the source-route and gate hypotheses;
do not replay IDF register writes blindly. No speculative RFPLL,
DAC, PMU/MPLL, AGC/PBUS or TX changes. No upstream PR.
