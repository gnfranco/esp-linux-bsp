# D74-A continuation — isolated MPDU word before the explicit SDK getter

2026-12-07; follows [the raw bridge](wifi-rx-observability-d74-raw-bridge.md),
BSP 803b8fd1deda1770cf2e3a128468d054d598bbfd. Native kernel input
c95c510c989b6018bc60100287aa27bb6bac1a99.

## Distinct question and predeclared criterion

The previous bridge proved exact agreement raw low16=109
and SDK B=109, but the second beacon arrived near the deadline
and no approved beacon followed raw/B. That remains inconclusive.
A new focused Codex audit rc=0 permitted a distinct experiment:
read the isolated word after the FIRST accepted beacon before
any explicit stats getter in the application, not after SDK A.
This removes possible prior explicit getter priming and gives
more time to witness continued RX without extending 400ms.
Audit SHA256 bd3fe1419648393376dd54316c588813ea7da140e3956e19cb7b818f16cc9592,
private d74-raw-first/audit.log.

Require one aligned 32-bit read of 2010430c followed immediately by
SDK B, count one across both, exact 0038e7ff clock and zero reset,
live RF guards before/after, ESP_OK, 0 < raw.low16 == B.rx_mpdu <
65535, and second independently accepted beacon strictly after
B within original deadline. All 51 old PHY words, route and
teardown/restore checks as before. No retry, longer window, or
new writes. The optional second getter C was deliberately omitted:
previous two-getter trial already proved dynamic statistics and
this trial asks only access interpretation and continued RX.
One-shot attempted flag, missed slot means no call/retry.
No stat enable/clear, active scan, TX, association, probe request.
SDK calibration can emit RF; independent monitor is a beacon
witness, not a proof of absence of emissions.

If passed, this plus prior pair and native guard audit can support
a narrowly guarded empirical diagnostic observer, not a formal
full-word access contract, negative PHY discriminator, BB preamble
proof or RFPLL lock. Linux access requires separate scope and
ownership/guard approval, and Linux native lifecycle remains
unqualified. Do not copy IDF clock differences or speculative
analog register settings.

## Implementation and QA

[Patch](d74/sdk-api/reference-first.patch) on exact prior bridge
source, one raw call and one SDK call, no other instrumenting getter.
Same 400ms/500ms reference bound, local slack 20ms and 1ms call
and adjacency bounds. Verified ELF generated exactly one aligned
word load of 2010430c in the noinline read function, no store.
Reproduction from pinned patch chain matched source; original
D68-C source restored. Incremental pinned ESP-IDF ninja -j3
passed on Linvora. Fourteen parser cases: valid, mismatch/boundary,
missing later beacon, ten rejection cases including guard,
address, trigger, word, order, duplicate, adjacency and SDK error.
Git diff --check passed. No Linux modification or build for the
reference.

| Artifact | SHA256 |
|---|---|
| Source | 7ab2715bfa56f800da4ddb23638368fd8c80e9f9743d398b6019e9e151d7ef56 |
| Patch | 5c7191c2d488a4ac7ab215c91c82436447130b78afadfccccb1e4cf9a2498447 |
| ELF | af5fb9f1f697fb2319b6d213d524ca815ee80f33c69fbb6cb5b308c63b795ede |
| App bin | ebcd6432deca30c9f53fd2fab8860db75dfe07ac04a4c1331c4d32d6eab08efe |
| Transport package | 58dddfd5f701d98a6c5b9ebadb92e26a797b528a3a2e6e815cb02c765ebb25c0 |
| Full candidate flash | 038ecc149d2f29b06b93c3d4578199ff2a47e9154f2f30260bc3d256749916d1 |

Bootloader, partition table, flasher args unchanged. Delta 11339
bytes over bridge app, independently reconstructed both machines.
W510 separate d74first-idf, same original backup/expected spans
and insulated physical bench.

## Physical reference — strict PASS

Window 393599..793599 us; four accepted beacons
486219, 588595, 690974, 793377 us, zero metadata rejections,
no other accepted mgmt frames, channel/timing/vectors OK.
All 51/51 PHY words valid. Isolated raw load 495006..495014
(8 us), word 00000021, low16=33. First explicit SDK getter
495033..495071 (38 us), ESP_OK, MPDU=33, RX_END=33, DATA=1,
AGC=1, BRX=31, NRX=0; raw-to-getter gap 19 us. Exact clock
0038e7ff, reset0, RF guards both sides; callback count 1/1
through both operations. Three valid beacons after B.

D74FIRST_S31_MPDU_RAW_BEFORE_SDK_PASS RX_AFTER=OBSERVED LOCK_UNKNOWN.
Empirical low16 interpretation and continued delivery established
without a preceding explicit stats getter in application; normal
SDK driver activity is not excluded, nor subtle side effects.
Together with former SDK pair this qualifies the reference-side
empirical discriminant, not a formal access contract in every
power/lifecycle state or native counter enable. Native D74-B may
be developed under the separate D73 ownership and guard audit,
default-off read-only diagnostic; no negative conclusion from
flat/fall/ceiling. No native beacon or lock proof.

## Restore and evidence

Bench/launch exit 0/0. Candidate verified before and after;
restore full original 16 MiB SHA256
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
passed, original runtime/boot, log screening, UART free,
monitor removed and managed frequency returned to 2442 MHz.
330 external captured beacons, zero kernel capture drops.
Private evidence SHA256
fc68c9abac9b5ad79fe50a864ecf35033bd05e9210d29116412080320d3ccd2c;
26/26 files verified on W510 and Linvora, independent replay PASS.
Linvora d74-raw-first/evidence; W510 d74first-idf.
No raw UART/RF capture, vendor binaries or domestic network IDs
published. No MMC functional qualification or upstream PR.
