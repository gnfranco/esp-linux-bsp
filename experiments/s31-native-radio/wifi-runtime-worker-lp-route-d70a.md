# D70-A — native/IDF Wi-Fi LP clock source differential

Date: 2026-12-06. Baseline kernel 5977fbce4d08c91f921161f0135dbe39b58f31ee,
BSP 4fca9aaecd636b140eb5f465b7be9f5096392860 (D69).

## Objective and silicon evidence

D69 did not produce native DMA frame evidence despite enabling COEX
alone; the D68-C IDF receiver did receive a validated beacon. The
IDF Wi-Fi LP clock selection is not part of the D68 v1 vector. In the
pinned S31 SDK commit 08e0d30a74ad0bfd5a34933142b80f45619ee410,
modem_clock_select_lp_clock_source (PERIPH_WIFI_MODULE) deselects all
Wi-Fi LP clock sources, selects one, sets the divisor field, and enables
WIFIPWR. The corresponding deselect path removes the gate. The S31
HAL uses modem_lpcon_ll_enable_wifi_lpclk_slow_osc for RC_SLOW.
MODEM_LPCON_WIFI_LP_CLK_CONF_REG is 0x2010f00c. Selector bits 0..3
are one-hot OSC_SLOW, OSC_FAST, XTAL, XTAL32K; divisor field [15:4].
Do not infer the effective frequency from the divisor field alone.

D70-A adds one read-only route observation to the same guarded phases
on proven IDF reference and native Linux. Do not write the selector,
gate WIFIPWR, enable COEX, copy PMU/MPLL policy, or modify RFPLL/analog
state. Preserve the 17-word v1 vector and separately identify valid
zero vs invalid all-ones.

## Reproducible reference

d70-a/generate-reference.py verifies the original D68-C reference.c
SHA-256 before applying the exact source patch to a separate file.
Original SHA-256:
55c37a9eeb7ebdcdcfe51784a780fd611d688da24fab34a130ab1ad1bd82a0bd.
Generated source SHA-256:
fdd0433c8e67a73b3268115e7bc9f46b66d1d007b4135ba10d61210675acc197.
The reference read has the existing full vector validity, RF power,
ANA domain and clock-gate checks both before the extra read and after.
The full sample timestamps are bounded by the D68-C validator.
No extra writes, association, active scan, deliberate TX, or probe
requests added. Official IDF calibration may emit RF. Reference source
was temporarily installed in the existing incremental build and then
the exact original source hash was restored; binary/artifacts private.
The host validates actual Beacon type/subtype, timing, metadata,
channel, v1 snapshot, and exact D70 route record association.

## IDF reference physical qualification

Pinned SDK/PHY/XTAL provenance as in D68-C. Rebuilt only the changed app;
bootloader, partition table and flash map hashes unchanged. Firmware app
SHA-256 595318044a22714699c87d513edbb72ac9156c92a5781df411519468dbe5c934;
new ELF SHA-256 7e36803739c11d44d59ab1ee65a2e04dd18fb31117791b08ec84c6b8041ac6f1.
The complete candidate SHA-256 is
dfb49e8223a0b6cf44e5b8b963248e6a97e3638362723314ff35605f8f3017de.
W510 independently reconstructed 13,384-byte BSDIFF40 delta over
D68-C3 and verified spans and complete digests.

- Reference channel 7, actual valid beacon count = 1 (200000 us).
- 51/51 original snapshot words valid, LOCK_UNKNOWN.
- LP route PRE/POST_RX/POST_WINDOW = 00000001/00000001/00000001;
  selector 0x1 (OSC_SLOW), divisor field 0. LPCON clock gate 0x7.
- D68C_BEACON_RX_PASS; D68C_VECTOR_PASS; D68C_REFERENCE_PASS;
  D70_IDF_ROUTE_PASS.
- Independently witnessed 961 beacons, 0 kernel drops.
- Full original flash digest restored, original runtime passed,
  UART_FREE, FINAL_STATUS=0, bench-exit-status=0.
- Archive SHA-256:
  9e4711a1a29e26b6aa276d86efefa5adef73c80b26daf955fc0cf9aed5a0e4be.
  25 evidence manifest files reverified on Linvora; unified
  validate_d70.py independently reproduced the route and reception.

Evidence in research d70-a/idf and W510 qualification-20261204/d70-a-idf.
No binary libraries, network identifiers or raw capture committed.

## Native implementation

Opt-in esp,phy-mac-on-rx-lp-route-snapshot-trial requires the full
D68 profile and rejects D69 COEX combination. Existing mapped LPCON
page, one extra read in each PRE/POST_RX/POST_WINDOW after the full v1
sample, exact gate word 0x4, full worker window guard/ownership/power/
deadline checks before and after the read. No new write or mapping.
Separate S31_RX_LP_ROUTE record matches v1 phase, generation and
timestamp. No records or additional reads with option absent.
The native validator requires full D68/D67 safety, all clocks gates
unchanged at 0x4 and no D69 events, three valid route records, and
reports raw DMA evidence separately from route evidence.

## Software qualification

Full worker host model: 58 groups each optimized and ASan/UBSan,
116 MODEL_PASS markers, exit 0. Extracted D68/D69/D70 model: four
D70 cases (valid zero, all-ones, guard loss before and after the
route read), default-off cases verify no route reads/records, new
cases verify identical write sequence against the legacy window.
Both optimized and sanitized extraction variants pass. Profile tests
cover missing prerequisites and incompatible COEX combination.
Unified parser tests cover separate native/ref records, timestamps,
phase, generation, missing/duplicate records, gate and validity,
including a valid zero. Legacy D65/D66/D67/D68 and D69 host model
regressions remain qualified. Strict checkpatch and diff --check
pass. Reused RV32 XIP build, -j3, xipImage SHA-256:
9f073804b4782ca5442d1e2699c93d68d05e80c1bf494003acdacc52dbcca195.
Sorted DTB diff from D68 adds only D70-A property; D69 COEX off.
Codex CLI implemented native read and models and timed out at 300 s;
reviewer inspected output, used the already built equivalent IDF
read-only variant, aligned the parser to the exact physical firmware,
and ran full independent QA. Duplicate orphan Codex model process
was stopped after timeout, not the independent qualification.

Native candidate-full SHA-256:
a25d0c75d544d68650b7ba6058038e6c1f329a6e94ff9765b22afe4c07cdc52f.
Kernel span SHA-256:
86d3dcb198e52e72d54db0f99de81938b53bdbe87717d26f0bf1cfe4d85d8a2f.
W510 independently reconstructed delta over D69 kernel span. Native
bench package SHA-256:
099226d0f5e1c93a6aebfe6568465d55b39f5be5b5117f27892c431dd25d5e6c.

## Native results

The terminal worker returned 0 and D70A_NATIVE_ROUTE_PHYSICAL_PASS.
The route word is 0x00000000 at PRE, POST_RX and POST_WINDOW
(valid=1 reason=ok); all four source-selector bits are zero.
Original v1 vectors are unchanged from D68 and identical across phases:
LPCON clock word 0x4, power-state word 0x66660000. 51/51 v1 and
3/3 additional route words valid, LOCK_UNKNOWN. No descriptor or
buffer changes; D70A_NATIVE_FRAME_EVIDENCE no-frame-evidence.
Requested RX hold 200000 us, elapsed 323203 us; POST_RX to POST_WINDOW
253371625 ns. Phase ns: 99959889625 / 100328677875 / 100582049500.
No additional writes added; MAC disable and analog inverse verified.

Independent monitor: 3,058 external beacons on 2442 MHz, zero
capture drops. RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS,
UART_FREE, FINAL_STATUS=0, bench exit 0. Both physical runs restored
the original 16 MiB SHA-256:
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.
Native evidence archive SHA-256:
4a7c17b1c2a4f3a999f6caf66619bc81cce1ee9029cc14719f96e07faf1fa3fd.
All 25 native manifest files reverified on Linvora. Evidence in
research d70-a/native and W510 qualification-20261204/d70-a-native.
Kernel commit 587ab1e4af99c671aca0e9fc375b7a5dcf637570.

## Differential and scope

| Field (all three phases) | Native | Receiving IDF |
|---|---|---|
| WIFI_LP_CLK_CONF @ 2010f00c | 00000000 | 00000001 |
| Source selector | None selected | OSC_SLOW |
| Divider field | 0 | 0 |
| LPCON_CLK_CONF @ 2010f018 | 00000004 | 00000007 |
| LPCON_CLK_CONF_POWER_ST @ 2010f020 | 66660000 | 66660000 |
| Frame evidence | None | One validated beacon |

The combined validator on archived UART records reproduced the
different route in all three phases and matched all 51 native v1
words to D68. No native reception is implied by the physical PASS.
The reference reported IDF 08e0d30a, PHY 100,dd4c590,Jul 14
2026,10:33:03, chip revision 0, XTAL 40000000 Hz; PS disabled,
bandwidth readback 1. Bandwidth set returned invalid argument,
as in the earlier qualified reference; readback and channel passed.
Validated beacon fc=128, sig_len=234, dump_len=238. Reference
candidate post-verification showed no persistent flash changes.

Pinned SDK header SHA-256 (S31):
- modem_lpcon_reg.h: 8b70d89d270234d39bc6e0ae439a7e63a86cecceff10c9d4ebeccefb81e62752
- clk_tree_defs.h: a6deec42634f79de5bb4cca4582d37c5356ab164c71134d73f193d728d11ee96
- lp_clkrst_reg.h: 0f545692ddb5bc4fd5fee64752871425cd0012090ee203701978bb654874f211

RC_SLOW is the default RTC slow clock, nominally about 136 kHz
per SDK header, not a measured Wi-Fi clock. The LP root configuration
and actual oscillator liveness must be distinguished from the modem
selector. Neither effective RFPLL lock nor LO frequency is established.

## Next discriminant: D70-B

First qualify the RC_SLOW root prerequisites/liveness using S31
clock-tree source and bounded, safe observations. A candidate may
then change only WIFI_LP_CLK_CONF bit 0 (0x0 -> 0x1 -> 0x0), preserving
the divider, with WIFIPWR and COEX both off (gate word 0x4).
Require exact prestate, verified disabled MAC RX before write,
worker ownership/lease/clock/power/deadline guards, phase readbacks
and exact inverse after verified RX disable. No new analog writes or
root-clock changes. This qualifies the selector configuration, not
clock propagation through the disabled gate or a beacon. If root
prerequisites cannot be established, stop and investigate that first.

Only after independent source-route qualification test WIFIPWR bit 0
(0x4 -> 0x5 -> 0x4) holding the qualified route, with COEX off,
and restore selector after verified gate disable. Compare frame
evidence and separate route/gate effects; do not copy the full IDF
word or claim lock from calibration completion. No upstream PR.
