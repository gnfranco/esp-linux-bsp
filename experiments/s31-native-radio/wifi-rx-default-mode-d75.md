# D75-A — S31 default Wi-Fi RX mode: source evidence (2026-12-07 UTC)

Baseline: Linux `3d87531ecb637ccb383c7c7fe49a6de1e84684f3`,
BSP `1d19aa4826241dede32c18a8a97b9de7112ba58d`,
ESP-IDF `08e0d30a74ad0bfd5a34933142b80f45619ee410`.
[D74-B](wifi-runtime-worker-mpdu-observe-d74.md) completed with a
valid flat zero MPDU pair, unchanged DMA, no native frame and
LOCK_UNKNOWN. Do not equate the diagnostic PASS with functional RX.

## Source and physical ROM audit

Codex CLI verified the receiving D74-A ELF and its S31
`esp_phy_enable_wrapper()` sequence in
`components/esp_wifi/esp32s31/esp_adapter.c`: after
`esp_phy_enable(PHY_MODEM_WIFI)`, it calls
`phy_wifi_enable_set(1)`, then the BB watchdog setup. The disable
wrapper requests 0 before PHY disable. S31
`components/esp_phy/include/esp_phy_init.h` describes this API as
default Wi-Fi receiving mode enable/close. No native matching request
was established. COEX independent LP selector (2010f008) remains
unmeasured but no reached programming or causal RX dependency was
identified: NO-GO for another COEX trial.

A new **RAM-only, O_RDONLY mask-ROM code** probe reused the qualified
D74 source-read procedure on the original Linux. It requires S31
chip ID 0x20, ECO0, direct JAL x0 dispatch, ROM-only range checks,
33 consecutive code words each double-read and compared, a 10 s
child alarm, exact target payload digest, UART exclusive use and
original runtime/fault screening before/after. No peripheral MMIO
read, ROM invocation, flash write or reboot was performed.

- Entry named by S31 ROM linker script: **0x2f80145c**.
- Actual target: **0x2f828220**.
- Function implements aligned 32-bit RMW of **0x20109c18, bit 1**:
  nonzero argument sets mask 0x00000002, zero clears that mask;
  all other bits preserved. No other MMIO access or calls in this
  function. This is a source-level register contract, not an
  assertion of RF lock or a packet-detect event.
- SDK S31 `modem_syscon_reg.h` identifies address as
  `MODEM_SYSCON_WIFI_BB_CFG_REG`, R/W whole word, reset zero;
  individual bit meanings are not in that header.
- **Native conflict:** D74's `s31_worker_mac_on_rx_live()` path
  (see actual driver guard around the
  `s31_worker_rx_word_matches(p->sys + 0x18, 0)` call) explicitly requires the entire word
  zero, as do several pre-RX guards. The earlier RX bootstrap
  deferred the unrelated vendor OR of 0x3800 because of this zero
  policy. Do NOT infer or program those other bits. The completed
  D74 joint worker is evidence of the qualified zero guard, not a
  direct live reference RX-mode capture.

## Physical result and provenance

D75_ROM_SOURCE_PASS; code probe exit 0, target SHA256 PASS,
same original boot ID, original cramfs RO, both harts, eth0 present,
fault screen before/after, UART_FREE. The unchanged flash was not
rewritten or rehashed in this RAM-only experiment. Probe
binary SHA256
`928ae9c79089ff70ac493e7bc732ba7396e2656a06f5182da7c7011edad8c265`.
Private evidence archive SHA256
`d4fd0d67a9b4da354aa79b4a6e9171bc5119f500b255966f6b17bbb35b5803e9`;
6/6 manifest items verified on W510 and Linvora. Private archives in
W510 qualification-20261204/d75-rom-rxmode and Linvora
wifi-first-20261127/d75-lifecycle. No raw ROM bytes or disassembly
published.

## Next gate

One paired, guarded read of WIFI_BB_CFG in the receiving passive
IDF window, after first validated channel-7 beacon and before a
later validated beacon; compare bit 1 with the native zero policy.
No new RF configuration or stats getter, no association/active scan
or deliberate TX. If bit 1 is SET, audit phase-aware native guards,
exact prestate zero, single bit set/verify, strict TX isolation and
reverse restore before D73 gate/route/FE inverses. If CLEAR or
inconclusive, no native change on this evidence alone. IDF RX mode
source is not yet a demonstrated native hardware causal fix.

This checkpoint is a physical ROM-source PASS, not reference
correlation or native reception. No kernel changes or upstream PR.

## D75-A — receiving reference correlation physically PASS

The pinned D74 raw-first reference was narrowed to a single guarded
pair of BB_CFG reads, removing both the raw MPDU read and SDK getter.
No added configuration stores, no SDK edits or ROM calls, no deliberate
TX, association, active scan or probe request. Official SDK calibration
may emit RF. Four parser test groups (both bit states, additional
beacons, invalid/mismatched guard/word/chronology, malformed/duplicate/
missing evidence) passed. Incremental IDF build on Linvora passed,
source and validators under [d75/reference](d75/reference/README.md).

- Channel 7/2442 MHz, two independently accepted beacons, first
  624012 us and second 726416 us; 4 rejected metadata records,
  no saturation. 400000 us capture window; 51/51 PHY words valid.
- BB_CFG matched `10003802/10003802`, 624982–625004 us (22 us),
  count 1 before and after, pre/post clock `0038e7ff`, reset 0,
  RF guards true. Later accepted beacon after the pair.
- `D75_REFERENCE_PASS WIFI_BB_CFG=0x10003802 BIT1=SET LOCK_UNKNOWN`.
  D74 native both live RX MPDU samples' pre/post guards required
  two reads of `00000000`. This is a confirmed, discrete configuration
  difference, not evidence that the bit alone suffices.
- IDF ELF SHA256 `bcaa3c7cf0f0ff05b0c0ad64120b2161baa66f101ec107fad64eb5c186194535`;
  app `2bf709b7c33ae4b62b8373561bd55c49557522b9824ec7b999bdcfa97e30a953`;
  candidate 16 MiB `23c5853ddbada39a510338ab47bd1be837bd2442562366fa3f2fa4fd5effce83`.
  First delta package rejected incorrect base hash before writing.
  Corrected transport script tested independently on Linvora; v2
  package SHA256 `d17d2762d5a0422f15bcf8807326ebdc2ce00f9cb6c4a7299d876f70b808fe65`.
- 1023 external monitor beacons, 0 drops. Candidate full digest
  before and after capture passed. Original full digest
  `552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`
  verified after all-span restore; original runtime, kernel fault
  screen, UART_FREE and monitor cleanup passed. Exit 0/0.
- Private archive SHA256
  `f82891e8123e8b685571b2fb089d36f33de82589d5133da3f282dc0ab32c077a`;
  26/26 manifest entries verified on both hosts, independent reference
  replay passed. W510 qualification-20261204/d75-reference-idf;
  Linvora wifi-first-20261127/d75-lifecycle/reference-evidence.

Codex native readiness audit: conditional GO, now reference condition
met. Implement default-off D75 on full D74/D73 profile, only exact
`0→2→0` for validated single bit 1. Keep all other bits zero (no
`0x10003800` copy). Use existing owned SYS aperture and scoped
joint guard with phase/attempt journal, independent clock/RF/lease/TX
guards, D73 gate 7 before SET/MAC enable and verified MAC disable
before BB restore, then D73/D72/D71/FE/policy inverses. Preserve strict
zero checks outside that scope, including the other pre-RX paths.
No speculative analog changes. Require software QA and physical
rollback before a D75-B qualification claim.

## D75-B1 — native SET observed, legacy nested guard fail-stop

**FAIL (no RX window reached), not a rejection of the RX-mode hypothesis.**
No code from B1 is published as qualified. The D74 kernel baseline
remains the published kernel. The tested D75 profile is default-off,
single property on D74 DTB. It changes only bit 1 of BB_CFG, with paired
exact endpoints, MAC disabled before the planned inverse, and no new
analog configuration or deliberate TX. PRE PHY/TIMG0 retained;
POST snapshots and early MPDU omitted only for D75 to preserve the 4 s
local deadline. Optional POST_WINDOW MPDU has its own 125 ms cutoff;
reservation refusal is inconclusive. SET deadline 350 ms, combined
DISABLE/RESTORE 500 ms, downstream inverse reserve 1000 ms.

Software QA: both Codex implementation calls timed out (124); inspected
and extended the actual patch; complete optimized + ASan/UBSan models,
122 D74 markers retained + 2 D75 = 124; D75 extracted edge model in
both modes and parser positive/negative cases; legacy D68 test mock
adapted for default-off new scope, all focused tests, diff --check,
strict checkpatch 0 errors/0 warnings/0 checks. These did not cover
the complete transitive legacy-zero path in the D75 scenario (below).
Initial incremental XIP link encountered binutils 2.42 relaxation of
a CALL_PLT to R_RISCV_RVC_JUMP in kernel/ptrace.o; build-only
`CFLAGS_ptrace.o=-mno-relax` disabled relaxation in kernel/ptrace.o
and arch/riscv/kernel/ptrace.o, no source changes to either. XIP
recompiled successfully, driver patch hash verified before/after.
XIP SHA256 3e00a80d7aa23d6971ad8e9a329577a64abe1bf45834d52cc42f6878cc25c20d.
D75 DTB adds exactly one property. Delta SHA256
01c8c99f3ea3560e9d77c15291774cd1922ee9980bea183db8c346197c76b164,
package 3267667028abe179466d3e067cbb6f36afd42f775af79667589021c207383115.
Candidate whole flash d6ed6108871375f3a7daf21c477ba4ce1a67fed633aa21d4c378fcc6e4c2b9ef.

Physical evidence (W510 D75-B1):
- Original digest and all spans verified before programming; candidate
  full digest PASS. Admission 3033798 us local, 37133 ms session;
  4 s local limit retained. D71/72/73 SET edges verified.
- D75 SET exact 0/0 before, one store, 2/2 after. SET 53880.687 us;
  guard refused, not verified; post-pair time 300.250 us.
- MAC enable store 0; DISABLE not reached; MPDU attempted/read/valid
  all 0. No RX window (elapsed 0), no inference from DMA.
- RESTORE discovered 2/2 but guard refused before any inverse store
  (879.250 us), no downstream inverse stores. Reset required, pinned
  fail-stop (no retry). Terminal worker refused as designed.
- 1806 external beacons, zero monitor drops; original full 16 MiB
  digest 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
  verified after restoring all modified spans; original runtime,
  kernel fault screen, UART_FREE and monitor deletion PASS.
  Exit 1/1 reflects the trial refusal, not failed flash restore.
- Private evidence SHA256
  bcb85f192c18bd8029a261d184103cc4953b70c5babdb2506f2ae83510079d9e,
  27/27 manifest entries independently verified on both hosts;
  D75_B1_FAIL_STOP_REPLAY_PASS RX_NOT_REACHED MPDU_NOT_READ.
  W510 qualification-20261204/d75-native-rx-mode; Linvora
  wifi-first-20261127/d75-lifecycle/native-impl/evidence.
  B1 tested source patch and image retained privately in b1-checkpoint.

Codex directed read-only postmortem confirmed a deterministic software
guard inconsistency: s31_d75_guard → s31_d71_read →
s31_d71_live → s31_rx_lp_route_guard → s31_worker_mac_rx_window_active →
s31_worker_rc_check → s31_worker_tsens_measure_check →
s31_worker_master_check → s31_worker_powered_reg4_check →
s31_worker_pbus_context requires SYS+0x18 zero twice; master also
calls s31_worker_freq_check, with the same literal zero requirement.
The powered REG4 RF/bias/FE/clock chain reaches freq_check indirectly
as well. The first failure is thus expected on a valid 2/2 read;
B1 cannot identify additional hardware effects. The focused edge model
mocked the transitive guard, so neither it nor the old profile
regression could expose this missing context. No proof of RF lock,
PHY detection, or native frame. Do not repeat B1.

D75-B2: thread the existing scoped RC context/edge-local exact pair
through every reachable nested read guard. All non-D75 calls and
PBUS writes must retain original zero checks, no mask broadening or
global policy changes. Add a real-extracted transitive model; ensure
mutation of either legacy-zero check causes failure; preserve
original guard ordering, deadline, ownership and TX isolation,
fail-stop and exact inverse. Rebuild and qualify only after software
QA. Codex CLI correction begun; no bench modification until QA.

## D75-B2 — scoped guard correction and physical qualification

Kernel commit 9be0386b6a0b6a9f6425bf0584f366f9fd0ad1ec.
Explicit RC scope through nested read-only validators; legacy wrappers
use NULL and retain zero requirements. PBUS writes, analog/TX isolation,
ownership, deadline, scope and fail-stop unchanged; no new MMIO writes.
Codex CLI read-only audit identified the complete transitive path. Its
implementation timed out; inspected actual changes and completed the
extracted model integration. Eight nested model scenarios cover the
healthy sequence, default-off and bad BB pairs, MAC/TX drift, dropped
ENABLE/DISABLE/RESTORE and fail-stop. Independently reintroducing either
old PBUS or frequency zero condition compiles and fails healthy case.
All focused tests/parsers pass; 126/126 optimized+ASan/UBSan markers
(122 historical + 2 D75 profile + 2 nested); strict checkpatch 0/0/0,
diff --check clean. Incremental XIP reused the B1 build-only ptrace
-mno-relax workaround; no ptrace source change. XIP SHA256
8d7fe32876a2f64a4100ff4ffbad03250388935f37808c5306d95417adf2bb47;
delta fbe14573ec124113ba9ff273a59522efcd2db6fe36317227db09a671758e3288;
package 3a7bd6c2010fb82a2838427e12947c9e9954bc0922a61496de3f2d989301a50d;
full candidate b4dd17ee07d63b2862b0d904fe2524afd0ba8b5f13412b70541ce2b843585c96.
Both hosts independently verified package, full image and spans.

First B2 physical admission refused before D75/MMIO SET: five static
TIMG0 PRE 0x00008381 readings within 53.875 us; other PRE observations
valid. No MAC enable or MPDU access; not proof of missing RC_SLOW.
1472 external beacons, zero monitor drops, original flash/runtime/UART
and monitor cleanup passed. Exit 1/1 for PRE refusal. Private evidence
6636f5fa980599fbf4b3ca3a3fe0cea55e13f9ab598a9bb55f9978ef9a236d2c,
27/27 manifest entries verified both hosts; independent PRE refusal
replay PASS. W510 qualification-20261204/d75-native-rx-mode-b2;
Linvora d75-lifecycle/native-b2/evidence. One identical retry justified
because the discriminating experiment had not been reached.

Identical retry: TIMG0 PRE counts 262/263/264/264/262; fresh activity.
D75 SET 0/0 → 2/2 verified; MAC enable 8005b000/8005b000; requested
hold 200000 us, effective worker window 414798 us; pre/post MPDU
scope valid; physical MPDU 2010430c = 00000000, low16=0. MAC
DISABLE 8005b000 → 0005b000 verified; D75 RESTORE 2/2 → 0/0 verified
before D73/D72/D71/FE inverses; all deadlines and inverse ordering
passed. No DMA descriptor or buffer changes. Outcome diagnostic-pass,
first_failure=none; terminal reset-required/pinned as designed.
1543 external beacons, zero monitor drops. Original integral 16 MiB
SHA256 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
verified; original runtime and fault screen, UART_FREE, monitor
cleanup and exit 0/0 all PASS. Private evidence archive SHA256
471537dd1120c4797a1e530f5e9e71aba5b237dd4f1ae57ab5c5a5d1a1b64719;
27/27 manifest entries verified independently on W510 and Linvora.
Replay with validate_d75.py --native terminal-dmesg.log --base 0x2f034000:
D75_BB_RX_MODE_DIAGNOSTIC_PASS BB=0/2/0 MPDU=ZERO low16=0
DMA=no-frame-evidence LOCK_UNKNOWN RX=UNVALIDATED.
W510 qualification-20261204/d75-native-rx-mode-b2-retry; Linvora
wifi-first-20261127/d75-lifecycle/native-b2/retry-evidence.
Do not conflate a valid zero MPDU statistic with proof that the PHY
saw no preamble; no native beacon or RFPLL lock validated. The bit1
trial alone does not suffice. Do not repeat it without new evidence.

## D76 next discriminator — preparation, not physical qualification

Directed Codex read-only audit did not establish S31 per-bit semantics,
reached writer or causal RX effect for the residual 0x10003800 (bit28,
bits11–13) of WIFI_BB_CFG. No copying or writing residual bits. Audit
SHA256 71aa6e1175eea65cb85c49ee15df4b9da01142f61c068ec0ac565b1139117704
(private log). Next read only: paired pre-promiscuous snapshot after
channel setup in existing IDF bridge guard (clock 0038e7ff, reset 0,
RF-live), compare residual separately against the existing physically
beacon-bracketed pair. Guard failure means no read/inconclusive.
Private prepared source d75-lifecycle/d76-preparation, two added MMIO
reads of already-qualified address only, no writes, same original
400 ms receive window. D75 4 and D76 6 parser test groups passed.
Not yet compiled or tried on physical S31; no change to native Linux.
