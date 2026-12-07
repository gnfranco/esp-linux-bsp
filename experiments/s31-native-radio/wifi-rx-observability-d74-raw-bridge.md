# D74-A continuation — isolated S31 MPDU word in an SDK receiver

2026-12-07; follows the [changing MAC statistics trial](wifi-rx-observability-d74-sdk-pair.md),
BSP 3868605ade417cd58e64a937168644fb49afcad8. Native kernel unchanged
c95c510c989b6018bc60100287aa27bb6bac1a99.

## Scope and predeclared criterion

After physically demonstrating a getter pair with MPDU and RX_END
6 -> 25, four accepted beacons, and a 7-us second getter, a focused
Codex review rc=0 permitted one isolated load of the same S31 MAC
word 2010430c in the pinned IDF passive RX reference. Audit SHA256
31482c05e760a98f123e1bae218565fa4b52023ba025266f31f9073b8686f529
(private d74-sdk-pair/raw-bridge-audit.log). The vendor getter
reads the entire word twice (CFO high16 then MPDU low16); together
with observed nonzero MPDU after the repeated reads in 7 us and
independent dbg_read_rx_count path, this argues against a simple
read-clear on every word load. It does not exclude other read effects,
a latch, hidden prerequisite, or a formally unavailable full-word
access contract.

Precisely one new aligned 32-bit read, reference-only: after
validated beacon 1 use getter A as before; after validated beacon 2
read the word once in isolation, immediately followed by guarded
SDK getter B. Require 0 < A.rx_mpdu < raw.low16 == B.rx_mpdu < 65535,
callback count exactly 2 throughout raw/B, same 400 ms window/500 ms
total bound, later independently accepted beacon, all 51 PHY reads
valid, same clock/reset/RF guards, no fault, teardown and restore.
No extra attempt to force agreement, no extension. Missing slot,
read/getter mismatch, no rise, or missing later beacon inconclusive.
A guard, hardware/fault, format or restore failure blocks qualification.
No Linux raw read is authorized merely by this experiment.

New [patch](d74/sdk-api/reference-raw.patch) on verified previous
pair source, exact CLK1 0038e7ff, reset 0 and live RF guard around
each operation. The one-shot flag prevents repeated raw load even
if the slot is interrupted; failed raw observation prevents SDK B.
Preserve callbacks, passive WIFI_MODE_NULL channel7, no added MMIO
configuration writes, stats enable, clear, active scan, association,
probe request or deliberate TX. Vendor calibration may emit RF;
monitor is beacon-source witness, not no-emission measurement.

## Build and QA

Incremental Linvora pinned ESP-IDF ninja -j3 PASS, reproducible
source matches candidate; original D68-C source restored. Verified
the compiled noinline read_mpdu_word comprises address loading,
exactly one aligned lw at 2010430c and return, without a store.
No vendor object or raw disassembly published. Eleven synthetic
parser cases passed (equality, mismatch, interrupted sequence,
and eight malformed/guard/timing/suspect-word cases); git diff
--check PASS. Kernel unchanged; no kernel build or native trial.

| Artifact | SHA256 |
|---|---|
| Reference source | 15ca070e0a6fd11a83c800b03c02224a1fcf7f72bae4cce505c011d8717a9134 |
| Patch | 85e51dab820676782b6ccac1ea58da000eec7bb5c959925b8d47427d4146c02c |
| ELF | a1cabd3575c99dbbccc67f2298ca8aadce179217a244167e6c7b44638c6eb474 |
| App bin | 25467d80c34132598972fa3e817c1ee140a4ca4f542948b019e1c4b9f5f253aa |
| Transport package | 463caf66495f7df7d104fc097df2b98fe90edf2e6335664d8e0855259cafd8fd |
| Full candidate flash | 4962dc4e88082704392a207fcf8542827f3fb8b20f72a76aded646b283b0f2f2 |

Bootloader, partition table and flasher config unchanged. Delta
13847 bytes over pair app, locally reconstructed with matching hash.
W510 separate d74bridge-idf directory, same original backup,
cross-machine expected span comparison and insulated bench.

## Physical reference result — inconclusive strict pass

Actual accepted beacon times 430436 and 737628 us in window
387680..787680. Two accepted beacons, six metadata rejections,
no accepted other management frames; no saturation, channel/timing
and 51 PHY reads valid. Getter A 435019..435055 (36 us), MPDU 2,
RX_END 2, data 2. Raw one-shot 745003..745011 (8 us), full word
0000006d (low16=109). Getter B 745025..745032 (7 us), MPDU 109,
RX_END 109, data 7, AGC 1, BRX 94, NRX 5. Raw/B gap 14 us.
All three operations retained callback count 1/1 or 2/2,
RF guard, clk 0038e7ff, rst 0 before/after; SDK ESP_OK.
The isolated low16 equals SDK B exactly and strictly exceeds A.
This is meaningful word/field agreement in a tested sequence;
does not prove an independent access contract.

The third accepted beacon timestamp is zero. The second accepted
beacon arrived 349948 us into the 400 ms window. Consequently
D74API_RX_AFTER=NOT_OBSERVED for B, D74PAIR_INCONCLUSIVE
missing_call_or_third_beacon, and D74BRIDGE_INCONCLUSIVE
missing_or_interrupted_sequence. **No D74BRIDGE PASS.** This does
not establish RX failure or read perturbation: the short remaining
window and metadata rejections may account for the missing beacon.
Do not infer which. No retry or extended window, per the
predeclared stopping criterion. Candidate's post-digest matched.

The isolated load agreement, the successful two SDK-call trial,
and the exact S31 field mapping are accumulated evidence.
The stricter post-load delivery criterion is still unmet;
isolated whole-word side effects, prerequisites and rollover or
saturation remain unproven. Native D74-B is not authorized by
this result. Do not copy IDF clock/analog settings or use other
ESP variants. LOCK_UNKNOWN; no native beacon.

## Conditional native readiness audit (not an implementation)

Codex completed separate focused read-only native D73 review,
rc=0, before receiving the final bridge capture; condition not
satisfied by the actual trial. It found the future hook in
drivers/soc/esp32s31-wifi-irq.c s31_worker_mac_rx_window_trial():
early after fully valid POST_RX, late after fully valid POST_WINDOW
and before disable: (D73 source ~6794-6829). The existing D73
clock guard expects CLK1 001be7ff, unlike IDF 0038e7ff, but both
enable MAC/APB bits 9/10; both modem reset words zero in native.
BT/FE-DAC differences and native RX lifecycle leave native
statistics enable/reset/increment behavior unqualified.

If the raw bridge/access contract is later qualified, first isolate
observer mapping of exactly 4 bytes 2010430c with exclusive
request_mem_region/ioremap ownership before timed activation.
Default off under current PREPARED generation, worker mutex,
owner/LP/PAU inhibit and D73 leases. Require RX ctrl 8005b000,
FE released, route/gate/map/force 1/7/66660000/4, D73 root/probe
and RF power endpoints, fresh PRE TIMG0 proof, reject d73_uncertain.
Bracket readl with live guard including s31_worker_rf_pwr_match,
retain 200ms request, min(outer deadline, entry+4s), existing
inverse/session reserve and full D73 teardown. A synchronous
readl has no software timeout here; deadlines gate admission,
not a hung bus. No extra reads after failure and no weakening
disable/restore uncertainty pinning.

One absolute sample shows readability only. Two samples in same
generation moving upward with unchanged DMA could support positive
MAC statistic activity, not BB preamble, exclusive beacon count or
RFPLL lock. Flat/fall/ceiling not a negative PHY witness without
native counter enable/lifecycle or positive control. Focus tests:
zero loads on opt-out, map/claim fail, stale ownership/lease,
clock/reset/PMU/route drift, invalid active snapshots, uncertainty,
exhausted reserve; reject all-ones and post-load guard loss, no
retry, exact existing inverse order and rollback. Validate counts,
generation, addresses, timing and full D73 teardown including
the narrow known MMC parser exception.

This is conditional engineering guidance. No native changes,
build or bench trial were made. The actual bridge got equality,
but no validated beacon after raw/B, so direct Linux NO-GO
remains; a distinct S31-specific source/access contract or
new discriminating qualified method is needed. No upstream PR.

Native readiness audit private report SHA256 ab373159c7436bd427973765d7b9453dd2611349e621e17dcf84f34af42cec97;
Linvora d74-raw-bridge/native-guard-audit.log.

## Rollback and provenance

The reference diagnostic exit 2 and bench/launch exit 2 reflect the
predeclared inconclusive outcome, not failed restoration. Candidate
full digest was verified before and after the assay with no
persistent change. All modified spans restored, original full
16 MiB SHA256
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
verified. Original runtime/boot, kernel screen and UART free
passed. Monitor removed, managed link still 2442 MHz. Independent
monitor 806 captured beacons, 808 packets received by filter,
zero packets dropped by kernel; no claim that all filter-delivered
packets were captured at shutdown or absence of DUT emissions.
No MMC functional qualification.

Private evidence archive SHA256
f39607628f794c452ce7cd697b2c5fb8cf1c1eb33609d3f807ba9ab42ef8c981;
26/26 files checked on W510 and Linvora. Independent host replay
returned 2 with exactly the expected inconclusive status.
Linvora d74-raw-bridge/evidence; W510 d74bridge-idf.
No raw UART/RF capture, vendor software, or network identities
published. Native kernel tracked files remain clean at D73.
