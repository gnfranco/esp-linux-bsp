# D74-B — guarded native MAC MPDU observation (2026-12-07 UTC)

Kernel parent c95c510c989b6018bc60100287aa27bb6bac1a99; qualified
kernel 3d87531ecb637ccb383c7c7fe49a6de1e84684f3. BSP parent
6ebfec93857cbd5a3d9f0c9acbf399ecfae46852.
Single discriminant: observe the S31 MAC MPDU statistic in the D73
RX window, after D74-A passive IDF raw-first empirical qualification.
No operational IDF, active scan, deliberate TX, association, probe or RFPLL writes.
## Scope and implementation

D74-B adds one optional experimental property
`esp,phy-mac-on-rx-mpdu-observe-trial`, requiring D73, no new configuration
writes. Claim exactly 4 bytes at S31 MAC 0x2010430c independently before
activation, map only that word; low16 is the SDK-correlated MPDU count.
Observe once after a valid POST_RX snapshot, once after POST_WINDOW,
with no retry, first slot must be valid; bracket with full S31 paired
live guards (lease, generation, clocks/resets, RF power, exact route=1,
gate=7, force=4, map=66660000, root, probe, PMU, FE and MAC RX state).
Fresh PRE RC_SLOW required. Reject all ones. Mapping failure, invalid
sample or insufficient budget does not change policy/rollback. Deferred
logging after verified disable, not in RX window. Existing D73 200000 us
requested hold and local 4 s deadline retained. Claim stays pinned on
the existing terminal uncertainty path.

Cutoff per observation=125 ms, motivated by ~36 ms D73 physical
paired guard plus a second such pair and margin. Admission early
>2201 ms (D71 500 + D72 250 + D73 250 + legacy post-RX 750 + hold
201 + two observation budgets 250), late >1125 ms (post-window snapshot
already captured, original inverses 1000 + own budget 125).
Synchronous MMIO access is not a hardware-bus timeout; failed guard
or crossed cutoff is not accepted. The strict parser first requires
D73, valid ordered timestamps, same local deadline, exact word/low16,
two accepted slots, and reports RISING/FLAT/FALL_OR_WRAP/CEILING.
Only RISING supports MAC-stat activity (not native frame; no evidence
of effective RFPLL lock). Other states inconclusive.

Reference: BSP 6ebfec93857cbd5a3d9f0c9acbf399ecfae46852 D74-A raw-first
physical PASS before explicit getter, word 00000021/low16=33 equals
SDK MPDU=33, 4 validated beacons, 3 after. Native observer is strictly
conditional on the existing software clock/power/ownership state;
not a guarantee that Linux PHY lifecycle is equivalent.

## Linvora QA

Codex CLI implementation and resumed review (original 300 s timeout,
resume stopped once ASan failed in sandbox; complete model rerun directly
on Linvora). No changes made to RF config. Focused extracted D74 guard
model: 36 cases, optimized and sanitized; 6 parser test groups, with
malformed records/clock/rollback/deadline rejection and all prior
focused parser/model tests. Full model marker comparison: exact 120
legacy D73 records + 2 D74_PROFILE_PASS (optimized/ASan+UBSan).
`git diff --check` and strict checkpatch: 0 errors, 0 warnings, 0 checks.
Incremental RV32 XIP build PASS, reuse original output dir and toolchain.
DTB decompiled diff shows exactly one opt-in property.
No physical bench build.

qa.log SHA256 8969f6ab3565a969fde9baf71a0cecef08f2e7f8cf1da43d99b4f6368c257f4f
model.log SHA256 0fdf72c74c0d9ab54bdbf74bb40d8bcfaddfd422488382392a8aa121a6e5dcaf
build.log SHA256 9b531da49edf3bbd1312f96a710039bee7e3b5ac1ec3b1540e56d0491175470b
xipImage SHA256 1814ce7d39c85b179b73f1ed34cb5d6147dbd94d79be3ddd7d23bb230cdd460b
package.tar.gz SHA256 772df3b421102a7bcf669edb6b93802a364d856a093781a05923ba89ee09d7f5
candidate full SHA256 b702cbf59d4063323736e4dcc49ba1f437d4cb664fd2ac3c90a36fcf1bce2741
original backup SHA256 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494

## Physical result — PASS diagnostic only, FLAT/INCONCLUSIVE

W510, channel 7/2442 MHz. Candidate verified in full. Full D73 parser
PASS, all 15 stable D71–73 paired samples, 51/51 PHY words,
15/15 TIMG0 measurements, fresh RC_SLOW PRE activity.
D73 route 1 / gate 7 / map 66660000 during RX. MAC control
8005b000. D73 admission local 2933405 us, session 35055 ms.
Requested hold unchanged (200000 us); effective worker elapsed
920059 us. Both samples before verified MAC disable, exact guards.
No descriptor-control or buffer changes; no frame evidence.

| Phase | Begin ns | End ns | Cutoff ns | Local ns | Session ms | Raw word | low16 |
|---|---:|---:|---:|---:|---:|---|---:|
| POST_RX | 113015921500 | 113127412562 | 113140921500 | 2338699562 | 34461 | 00000000 | 0 |
| POST_WINDOW | 113567036500 | 113677808500 | 113692036500 | 1787584562 | 33909 | 00000000 | 0 |

Both attempted/read/valid/pre_guard/post_guard=1, reason=ok.
Bracket durations 111491062 and 110772000 ns. Paired D71 result
FE release 112375933312, RX start 112777350375, disable verified
113715330437, FE inverse at 114070172687 (ns). Sequence D73
preserved, verified MAC disable and analog restore.

```text
D73_COEX_ON_WIFIPWR_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE
D74_MPDU_OBSERVER_DIAGNOSTIC_PASS MAC_STAT=FLAT early=0 late=0 interpretation=INCONCLUSIVE
S31_MAC_RX_WINDOW_PHYSICAL_PASS
S31_RX_ANALOG_PHYSICAL_PASS
```

This establishes safe execution and valid observation under the
qualified guard context, NOT successful Wi-Fi reception. Zero MPDU
motion does not discriminate missing PHY detection versus absent
counter lifecycle or qualifying events. No decoded native frame.
LOCK_UNKNOWN. No claim of MMC functional qualification.

## Restore and independent evidence

Launch/bench status 0/0. BASELINE_DIGEST_PASS,
CANDIDATE_FULL_DIGEST_PASS, MASTER_TERMINAL_CAPTURE_RC=0,
RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE,
FINAL_STATUS=0. Full original 16 MiB digest matched the known
SHA256 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
backup; original boot/runtime screened, managed frequency 2442 MHz,
monitor removed. 2111 external beacons, zero kernel capture drops.

W510 private evidence:
`$Q/d74-native-mpdu/evidence`, `evidence.tar.gz`.
Linvora private evidence:
`$R/d74-native-mpdu/evidence`, `evidence.tar.gz`.
Evidence archive SHA256
8ba03402fa9e009599cbcf455850932c50078cb5dc6b98b21212589532ee18d0,
27/27 entries verified on both hosts. Reused previous candidate
kernel delta, no W510 builds or computational QA. Independent
Linvora replay both D73 and D74 PASS; old D73 trace correctly
rejected as D74, no false certification.
Independent replay SHA256
b20bcd7265be39d5e29d80233cca377a0364d9876b54010adbd2b4510c537819 (D73),
295799992c84f34967969508add385cca89877c8ff50c1f2d3d4230bf409b953 (D74).

Replay:
```bash
log="$R/d74-native-mpdu/evidence/terminal-dmesg.log"
base=$(sed -n 's/.*S31_RX_DMA_PREP base=\(0x[0-9a-f]*\).*/\1/p' "$log" | head -1)
PYTHONDONTWRITEBYTECODE=1 python3 -B "$E/validate_d74.py" --native "$log" --base "$base"
```

## Next discriminant: lifecycle trace, not another blind native trial

Focused postmortem Codex CLI audit PASS (read-only existing S31
evidence), log SHA256
7f1486967fc794924e03b2bcb357a97e5d582cb4c75ee0abd83c90fa2c931fdb.
NO-GO new MMIO probe: no reviewed S31 source qualifies a safe
BB-before-MAC packet witness or proves a counter-enable state.
The exact S31 statistics-clear routine uses 20104c00[16] and pulses
20104308[0] high/low; IDF hal_init clears the 20104c00 word and
hal_deinit sets 20104308[0]. These are software operations, not
proven active-RX semantics; D73 already observed 20104c00 zero.
Do not copy or pulse those fields in Linux.

GO investigate tracing the existing S31 lifecycle RMW, without new
MMIO read/write: owner-side RAM record of already loaded/written
values, placement relative to MAC init and active RX, trace coverage
explicit (ROM-untraced path unknown). Feasibility in available
IDF source/ELF must be established before changing the reference.
Correlate before first valid beacon, retain raw-first/SDK agreement
and later valid beacon, passive channel 7 and same deadline.
Independent RF capture match by BSSID/sequence control/TSF only in
private evidence. No causal inference from elapsed time alone.
No new live 20104308 read until whole-word access contract and
guarded reference evidence qualify it. No speculative RF changes.
Do not repeat a longer flat native test without a new discriminant.

## Follow-up feasibility — no source-level RMW trace

A second bounded Codex CLI read-only audit matched the exact
D74-A ELF provenance and examined the S31 link map, public init
source, and earlier counter audit. Log SHA256
aab23b59616930ab4385285d3af5ccc346ad5473dabc4bb13590ba0f72191f11.

- Linked startup route: wifi_hw_start -> ic_set_interrupt_handler
  -> hal_init. The reviewed hal_init writes zero to 20104c00;
  there is no proven 20104308[0] RMW on this path before the
  first beacon. Undocumented ROM behavior remains unknown.
- Linked stop route: wifi_hw_stop -> ic_clear_interrupt_handler
  -> hal_deinit. Confirmed bit-0 RMW is internal to the proprietary
  S31 library. The two statistics-clear functions are discarded
  in this exact receiving ELF, so neither qualifies as an executed
  pre-beacon source witness.
- Public HAL/API does not expose the internal loaded or stored word.
  A source-level trace of that RMW is NO-GO without modifying
  proprietary code or introducing new MMIO. Do neither.
- A RAM timeline of existing public init/start/promiscuous
  enable/readback/disable/stop calls is low risk, but the prior
  receiving raw-first timeline already covers the decisive RX window.
  Repeating that experiment alone would not resolve counter state or
  the native FLAT result.

Therefore no subsequent physical test was launched. Further
discriminating silicon-specific evidence is needed: identify a
new, safe PHY/BB witness or an actually reached native-versus-IDF
lifecycle boundary with observable state; do not assume undocumented
bits enable RX. D74 remains verified diagnostic PASS, not Wi-Fi
functional PASS. No edits to kernel/SDK, no build, no physical access
in this follow-up audit.

No upstream PR. No private captures, vendor binary/disassembly or
network identities published.
