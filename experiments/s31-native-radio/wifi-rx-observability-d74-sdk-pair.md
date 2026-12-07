# D74-A continuation — two SDK statistics snapshots separated by validated beacons

2026-12-07; follows the [single guarded SDK call](wifi-rx-observability-d74-sdk-api.md)
published at a95f7facadc5df0162ceabbb637aaf2239cb0230. Native kernel
remains c95c510c989b6018bc60100287aa27bb6bac1a99; no D74-B raw accessor.

## Question and predeclared criterion

The first reference-only trial demonstrated a valid passive management
beacon before and after the vendor getter, with a populated MAC
statistics buffer. It did not establish changing statistics. A
focused Codex CLI followup, rc=0, 300 s bound, report SHA256
46785d33fe60d1e859822c13e2a7a58383b01389dd25bc4d640c3058ecd17f38
(private d74-sdk-api-audit/pair-audit.log), permits a **single** trial
with two bounded SDK calls in the same 400 ms observation window,
first after accepted beacon 1 and before beacon 2, second after
beacon 2 and before beacon 3. Require both calls return ESP_OK,
same clock/reset/RF guards, valid 17-word PHY vectors, no faults,
later accepted beacon, proper teardown and full restoration.
Positive discriminant: strictly increasing MPDU or RX_END with
both below 65535. Missing slot/third beacon, ambiguous ordering,
fall/flat/ceiling all mean inconclusive; no additional calls or
lengthened window. A statistical rise is not necessarily caused by
that particular beacon, and does not establish BB preamble detect.

## Implementation and QA

Reference patch [reference-pair.patch](d74/sdk-api/reference-pair.patch)
on the exact previous generated single-call source. The application
keeps only timestamps of the first three independently accepted
beacons; no additional frame/identity data logged. The two
zero-initialized RAM buffers are sampled only in the app task,
with the existing power, clock, reset and timing checks.
The prior valid slot (including exact callback count and <=1000 us
getter duration) is mandatory before the second. Call or slot
failure stops additional sampling. The deadline margin is still
20 ms. No new configuration writes or raw RX counter reads, no
stats enable or clear, no association, active scan, probe request,
deliberate TX. Ordinary SDK calibration may emit RF. No claim
of absence of DUT RF emission from monitor beacons.

Incremental pinned ESP-IDF ninja -j3 on Linvora-dev passed;
the original reference.c restored byte-for-byte, source regenerated
exactly using published D68-C/D70-A/single-call patches. Parser
12 synthetic cases: rise, flat, fall, ceiling, missing third,
ordering, and six rejection tests. Git diff --check passed.
The original D68/D70 validators and first-call validator are
reused with the same 400 ms/500 ms window contract.

| Artifact | SHA256 |
|---|---|
| Reference source | 1f41735bcbe66c97db82c0e14946c401718d28f3a956bb4d3d9e474d8359ba17 |
| Patch | 5a641bbf41f76664717b9ea10196bc54112174390fc63be853b3d1d71d0846a4 |
| ELF | 18c6e639ec7e868d6c759a5c433660700e4c9da8a30621181c8ffdd0dd3cdd10 |
| App bin | 4594f3d4a5c16fa850d40fc10ed60e40fef81bdd0b5cfb25c5c953d66f56eb71 |
| Transport package | 92373704d8b21910461d06af10c806d953781e86da83ada3f34d13a5baff15d7 |
| Full candidate flash | 416c73330a2b50caf570f60445680d4e575313f763ec3f53dee119fca7ac2e28 |

Unchanged bootloader, partition table, flasher args. Delta 13521
bytes over the single-SDK reference; verified local reconstruction.
W510 independently checked transport, backup, all candidate and
rollback spans and expected full digest reference. Separate
qualification-20261204/d74pair-idf directory, reuse of first
trial's insulated bench with guarded full rollback.

## Physical reference observations

Actual UART: window 393482..793482 us, 4 validated beacon
callbacks at 434883, 537300, 639692, and 742114 us. Three
metadata rejections, six independently accepted other management
frames, no saturation, channel/timing/vectors OK. The first
getter runs 435032..435075 (43 us) with count 1/1; second
545026..545033 (7 us) with count 2/2. Both return ESP_OK; RF
guards and MAC/APB clock 0038e7ff, reset 00000000 both sides.
The third and fourth beacon callbacks follow the second call.

| Statistic | Sample 1 | Sample 2 | Change |
|---|---:|---:|---:|
| MPDU | 6 | 25 | +19 |
| RX_END | 6 | 25 | +19 |
| RX_DATASUC | 4 | 12 | +8 |
| BRX_ERR_AGC | 0 | 0 | 0 |
| BRX_ERR | 0 | 7 | +7 |
| NRX_ERR | 0 | 3 | +3 |

The observed order satisfies the declared positive criterion.
This is a demonstrated changing MAC statistic in an active receiving
S31 during a bounded passive reference trial, with subsequent validated
delivery. Not attribution of increments to the beacon stream or
theoretical inference about exclusive counts, wrap or saturation.
In particular, no BB detection inference and no RFPLL LOCK claim.

## Rollback and provenance

D74PAIR_LIVE_MAC_STAT_CHANGE_PASS fields=mpdu,end; raw access
semantics UNVALIDATED. Independent monitor 886 external 2442 MHz
beacons, zero capture drops. Candidate full digest verified before
and after trial; no persistent change. All modified spans restored,
original 16 MiB SHA256
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
verified, original runtime and kernel log screen passed, UART free,
monitor removed and managed frequency returned to 2442 MHz.
Bench exit 0, launch exit 0. No MMC functional qualification.

Private evidence archive SHA256
433a1badc1a3e7bef7e6c8a3e47d5a203e4d43c3f34efd226c2146762d6a37d2;
26/26 files verified on W510 and Linvora. Independent host replay
PASS. Linvora d74-sdk-pair/evidence; W510 d74pair-idf.
No raw UART, RF capture, vendor binary or network identity published.

## Further gate

Third focused Codex review (rc=0) permits one guarded aligned raw
load of 2010430c in the same pinned IDF reference only: first SDK A
after beacon 1; after beacon 2 one isolated raw load, immediately
SDK B, with count two throughout; require 0 < A < raw.low16 == B <
65535, exact clocks/reset and later accepted beacon by the same
400 ms deadline. The prior 7-us getter with MPDU 25 is additional
physical evidence against simple repeated word read-to-clear. This
is a narrow empirical bridge, not permission for Linux MMIO.
No added config writes, no retry to force a pass, no upstream PR.
