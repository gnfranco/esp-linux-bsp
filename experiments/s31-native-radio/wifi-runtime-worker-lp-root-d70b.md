# D70-B — RC_SLOW root prerequisites, read-only

Date 2026-12-06. Baseline kernel 587ab1e4af99c671aca0e9fc375b7a5dcf637570,
BSP 970effb578e3bdf924ca39628b65b9cc3c77e0f6 (D70-A).
D70-A showed native Wi-Fi LP selector=0 and IDF receiving selector=1
(OSC_SLOW), with different WIFIPWR/COEX gates. Do not select or gate
until root prerequisites and liveness are established.

## Audit and decision

Pinned IDF 08e0d30a74ad0bfd5a34933142b80f45619ee410:
S31 modem clock HAL refers to RC_SLOW as the modem OSC_SLOW input.
The independent RTC_SLOW consumer mux selects RC_SLOW at
LP_AONCLKRST_ROOT_CLK_CONF[25:23]=0. No proof that the modem OSC_SLOW
is downstream of that RTC mux. LP_AONCLKRST_CLK_SOSC_OEN is a probe
output enable, not oscillator power or liveness.

esp_system/port/soc/esp32s31/clk.c explicitly keeps the internal 136 kHz
oscillator on and writes LP clock power policy (pd_osc=0) using
PMU_MODE_LP_ACTIVE=0. The HAL stores lp_sys[mode].clk_power,
offset 0xd0 in the S31 struct, named HP_SLEEP_LP_CK_POWER in the
register header. Bit31 is PD_OSC_CLK. This is programmed policy, not
an oscillator lock or frequency measurement; 136 kHz is nominal.

RTC_TIMER at 0x20800000 has buffered counter words +0x14/+0x18.
Pinned rtc_timer_ll_get_cycle_count explicitly writes MAIN_TIMER_UPDATE
(bit27 of +0x10) first. Repeated reads of stale buffers do not prove
liveness. No owned native RTC counter path exists in the qualified
Linux config (RTC_CLASS and DEVMEM disabled); the active OpenSBI tree
has no S31 RTC timer use. No fresh liveness evidence is available.
Use a read-only prerequisite experiment now. A future owned,
guarded fresh RTC snapshot or equivalent independent calibrated
measurement must establish oscillator liveness; do not write a root
mux, power policy, probe gate, RTC alarm or analog tuner speculatively.

## Implementation

Opt-in esp,phy-mac-on-rx-lp-root-snapshot-trial requires D70-A (and
thus the full D68 profile, gate 0x4, COEX off), uses existing LP AON
regmap and PMU map, no new mapping and no MMIO writes. After a valid
zero D70-A selector, read three words twice, with full window guard
before each pass and after both, reject regmap errors, invalid all-ones
and unstable pairs. Preserve D68 and D70-A records. New v1 records
S31_RX_LP_ROOT have matching generation/phase/timestamp and explicit
live=unknown. Configuration fields are not measured clocks.

| Address | Field |
|---|---|
| 20701000 | RTC root mux [25:23] |
| 20701004 | Clock probe SOSC OEN bit9 |
| 207040d0 | LP active clock power policy, PD_OSC_CLK bit31 |

Codex CLI session 01a24cd9-e5fd-7b91-95ec-f76099a802e1 produced audit,
kernel patch, overlay, tests and validator; timed out at 300 seconds.
Independent reviewer fixed legacy extracted-model stubs and type
names and ran QA. Audit in private research d70-b-audit. The D70-B
root collector has its own focused extracted model with guard loss,
read failure, unstable pair, invalid word and route prerequisites.
Parser checks each matched root record and excludes all-ones and
false liveness. Legacy default-off model forbids root reads and logs.

## QA and candidate

XIP SHA-256 c2491ce46ba28e62d5fc426cba01d1eee7accde7cc5a82d5c525ce83404d7bec.
Only added root snapshot property to D70-A DTB; independently diffed.
W510 reconstructed the delta over D70-A, and verified all package
and span digests. Candidate kernel span SHA-256
e9f8ba3b5e47bc678efdcbd4e0d176e4e4a3cb4380c709f64d141b8da016aaec.
Candidate full SHA-256 bd17e563763cf1248d8464cfe4d45091539ed9e948c286eb6aa9f57784b76d94.
Package SHA-256 f6a8205aef67a8edf67d65c14de868aa756c770716b87157a91520dfb902c9ed.

Pinned source SHA-256:

- b3ebe505a1a077b49f211129c815dc65dfc89787f698202e1da7a556bd98e970  components/esp_system/port/soc/esp32s31/clk.c
- 19ce4e6445d83e6aa6737d6120a50503c994b6c89a5b40a9258f837073a92bad  components/esp_hal_rtc_timer/esp32s31/include/hal/rtc_timer_ll.h
- fa93613bccb20826ebccc1e453820c0ee019be6a5721757ae082780386c82cf4  components/soc/esp32s31/register/soc/rtc_timer_reg.h
- b1a04a306b9d7ee908e2f7b083d42b7a634f8687b6ee034cfe6f54f385e0d816  components/soc/esp32s31/register/soc/pmu_reg.h
- 5fc84c7569f9f24e193b0205728a647768c7c289b39d5ce679c50db7d8352e28  components/soc/esp32s31/register/soc/pmu_struct.h

Full 116 model markers (58 optimized and 58 ASan/UBSan), exit 0.
D68/D69/D70 extracted window passed both modes, focused root capture
passed optimized and sanitized, D65-D70 parser synthetic PASS.
Kernel strict checkpatch and both diff --check pass.

## Physical result (native)

Master terminal capture rc=0, D70B_ROOT_DIAGNOSTIC_PHYSICAL_PASS,
D70A_NATIVE_ROUTE_PHYSICAL_PASS and S31_PHY_SNAPSHOT_PHYSICAL_PASS.
The three phases match D68 v1 exactly (51/51 valid, LOCK_UNKNOWN)
and D70-A selector=00000000 with gate=00000004 (3/3 valid).
All nine published root words valid; each individually compared
with the second guarded read. Three identical vectors:

| Word | PRE | POST_RX | POST_WINDOW |
|---|---|---|---|
| 20701000 | 04000000 | 04000000 | 04000000 |
| 20701004 | 00000000 | 00000000 | 00000000 |
| 207040d0 | 40000000 | 40000000 | 40000000 |

Slow mux = 0 (RC_SLOW); SOSC probe output disabled; programmed
PD_OSC_CLK clear. The configured RTC supply/mux prerequisites
agree with the nominal RC_SLOW policy. This is not a measurement
of RC_SLOW activity or modem-path propagation. The native Wi-Fi
source remains deselected; COEX and WIFIPWR both off.
No descriptor control changes and no buffer changes: no-frame-evidence.
Requested RX hold 200000 us, elapsed 425929 us. POST_RX to POST_WINDOW
305005625 ns; phase ns 96945122062 / 97396972437 / 97701978062.
MAC RX disable and analog restore verified, owner pinned.

## Next discriminant: fresh oscillator measurement

Do not write source selector or gate yet. D70-B qualified configuration,
not liveness. Separate audit under research d70-b-liveness-audit,
Codex session 01a24ce3-3948-7a31-89c3-d713d3957574. The smallest
candidate counter measurement is two fresh RTC timer snapshots,
with source and power invariants, independent native 16 MHz SYSTIMER
timebase and bounded positive modulo-48-bit tick delta.

The S31 RTC block DATE is 0x208003fc[30:0] = 0x02508050; bit31
is CLK_EN (retain, do not change). UPDATE is 0x20800010, WT bit27
and persistent mask 0xf4000000. Do not write/replay other bits.
BUF0 is 0x20800014 / 0x20800018 (low 32, high 16). Snapshot latch
ownership must be exclusive, including retained ROM/LP/firmware,
not just Linux resource ownership; the active RTC aperture and
RTC-specific access, LP reset/power path, exact boot provenance,
and any alarm/interrupt consumers must be qualified first.
Require LP_TIMER_RST_EN clear at 0x2070100c bit31 and independent
timebase; no suspend, no root or RF policy writes. If safe route
and ownership remain unproven, do not access or strobe the RTC.
Do not reset/disable the LP CPU to force an ownership assumption.
The already-routed external SOSC probe alternative is unavailable
in this native state (OEN=0); an externally measured clock output
on an explicitly owned unused pin would need its own route audit.

The focused second Codex audit completed (exit 0), report SHA-256
05ae2a9bd1461c8455c88a0fa0ab7b65fdc107718487f59d41d08b96f626da2f.
It matched the D70-A IDF binary/ELF hashes to the measured reference
boot and confirmed via pinned CLK_CAL_RTC_SLOW implementation and
ELF call path that startup selects the internal RC_SLOW and loops
until a nonzero 1024-cycle calibration against XTAL succeeds.
The validated reference application therefore implies successful
startup RC_SLOW calibration on that boot, not a measured frequency
at the RX phase. No equivalent native evidence was found.
The RTC-specific security register LP_PERI_PMS_LP_TIMER at
0x20706024 needs an effective-mode permission audit in addition to
OpenSBI's broad APM grant. Exact retained SPL/ROM/LP handoff and
snapshot latch ownership are not established. Do not equate
LP_CPU WAITI_RDY or earlier LP_PWR OFF snapshot with continuous
exclusive ownership. A direct calibration via TIMG0 is an
alternative, but also requires a separate audit of timer ownership,
calibration clock source/divider and absence of reset side effects.

## Rollback and archived evidence

Independent channel-7 monitor: 3,002 external beacons, zero kernel
drops. RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE,
FINAL_STATUS=0, bench and launch exit 0.
Original SHA-256 of all 16 MiB:
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.
Private evidence archive SHA-256:
855e98e3d9682b538c612d2fa079f39cd8b5fb5e162bdaadda027f9b3a31f39e.
All 25 manifest files reverified independently on Linvora.
Both the published parser and private independent parser checked the
single terminal-dmesg trace; all 51 words matched the D70-A v1 trace.
Evidence: research d70-b, W510 qualification-20261204/d70-b.
Kernel commit 3d667e206aa1562d9e0eff455cba63bea3708a8d.
No proprietary libraries, raw disassembly or RF network identifiers
published. D70-B is a configuration/rollback PASS, not liveness
or native reception. No upstream PR.
