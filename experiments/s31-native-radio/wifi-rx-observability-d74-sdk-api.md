# D74-A continuation — guarded vendor statistics getter in passive reference

2026-12-07; kernel D73 c95c510c989b6018bc60100287aa27bb6bac1a99
unchanged. BSP input 1ad8bf84c356543ac1165929e7c5d23507f177f8.
This continues [the D74-A audit](wifi-rx-observability-d74a.md);
the no-go for raw MMIO and native D74-B stands. A narrower path was
audited and authorized solely in the pinned receiving ESP-IDF reference.

## Source and experiment

Codex CLI focused read-only audit rc=0, 300 s bound; output SHA256
dbf5818acd67ad551cf7976a1430f16955cc91bb5eec0bb5f38abe74f0c66dde,
private d74-sdk-api-audit/audit.log. Pinned SDK
08e0d30a74ad0bfd5a34933142b80f45619ee410;
Wi-Fi blob commit 66c5b501748947811e5d6d33f4c70ab3e05944ff.
The iTWT example explicitly supports esp32s31 and invokes the
private esp_test_get_hw_rx_statistics in active Wi-Fi.
CONFIG_ESP_WIFI_ENABLE_WIFI_RX_STATS is off in D70-A; the separate
enable path allocates software storage, while the actual S31
getter does not consult the enable/mode state. The original software
stats setting is unchanged. The SDK getter has 41 MAC loads, no calls,
stores only to caller RAM, and returns ESP_OK for non-null storage.
Separate explicit clear routine remains uncalled. The repeated word
loads are evidence against simple clear-on-read of MPDU low16, but
not a hardware access/atomicity or increment-path specification.
No raw MAC sampler was inserted.

The D74 reference is generated from verified D68-C and D70-A sources
with [an additional patch](d74/sdk-api/reference-api.patch).
The existing setup (WIFI_MODE_NULL, channel 7, passive management
promiscuous callback, no association/active scan/probe request/TX)
and 17-word vector/LP route remain the same. The reference observation
window was extended from 200 to 400 ms with a strict overall 500 ms
bound, because D70-A received its only proven beacon at 189746 us
into the 200 ms window. Linux timing is not changed. The single call
is made only in the application task after an independently accepted
beacon, at least 20 ms before deadline. The callback count is locked
only for the count snapshots, not over the SDK call.

The existing RF domain guard is checked before and after the
SDK call; S31-header-confirmed MAC/APB clock bits 9/10 in
20109c14 and MAC/BB reset bits 9/8 in 20109c10 are also checked.
Compile-time assertions confirm the 92-byte SDK ABI and offsets of
the six selected fields. No stats enable/clear, new configuration
writes, raw counter reads, association or deliberate TX. The official
IDF initialization/calibration may emit RF; the external passive
beacon witness is not a measurement of absence of DUT emissions.
The matched historical D70-A run is callback-only (200 ms), not
a same-duration or same-boot randomized getter-off control.

## Build and software checks

Only cached incremental IDF build on Linvora-dev, ninja -j3, rc=0.
The base source was restored byte-for-byte; source regeneration from
published D68/D70 reproduced the candidate exactly. Parser checks:
2 positive cases and 10 negative cases (no call, guard, reset, clock,
return status, missing prior callback, deadline, width, duplicate
record, inconsistent timestamps); git diff --check passed.
Native kernel was not modified/rebuilt. The independent physical
validator includes the original metadata and vector checks, D70
LP route checker, and the new bounded getter record checker.
Snapshot PASS does not mean functional native Wi-Fi or semantics PASS.

| Artifact | SHA256 |
|---|---|
| D70-A original source | fdd0433c8e67a73b3268115e7bc9f46b66d1d007b4135ba10d61210675acc197 |
| Generated reference.c | 98266c85c201d616936aed36e5564e40cde4bcdea5ebb467db2f3f7a1ef4325a |
| Reference patch | 794281c97cd109101fa614c305dd872fb56a4e259cd1b2f2f0410fca6dc09cfa |
| ELF | af3557a37c63bc53a4c50870a63cf3cfc3b2c680a5bf1f7351c03066c902b634 |
| App bin | 1468c0951095456e2b4282c197f11f95a015786939f266081bda73009b94af24 |
| Bootloader, unchanged | 86dac6ceb9ed24728cacde7ef70982d5d804beca31ec7926a8d2cda4a1b671ea |
| Partition table, unchanged | 7f00b6c042a89b15b0cac534f82ed988caf29278ff5700b0c511eb1b5bb7c820 |
| Transport package | c497e9ad02f8bb7a29f53460b81186f2ef4f24dcf653d03853276c03cb254cf4 |
| Full candidate flash | e142b84ccf4b681237a21d13958f1bbb8f4ed1259d0ee751dc94b6e09e8621a7 |

Delta over D70-A app 16026 bytes; locally reconstructed and verified.
W510 independently reconstructed and checked the package, original
backup, expected spans and full candidate digest before bench.
The qualified D70-A bench scripts were reused, with explicit
cross-machine span manifest comparison and added validator.
W510 launched under a sleep/shutdown inhibitor; only lightweight
physical preparation, verification, capture and original restoration.

## Physical receiver result

Actual UART (before final restoration report); chip revision 0,
40 MHz crystal, elf af3557a37 prefix, channel 7, 2442 MHz.
Session timestamps in ESP timer microseconds:
window 393349..793349; first accepted beacon 513957,
last accepted beacon 718759. Two validated beacons, five metadata
rejections, no accepted other management frames; no saturation.
All 51/51 PHY words valid. SDK getter called exactly once,
515013..515048 (35 us), before/after callback count 1/1.
RF guards valid both; MAC/APB clock word 0038e7ff and reset
word 00000000 both. Getter returned ESP_OK.

| SDK statistic | Observed value |
|---|---:|
| rx_mpdu | 121 |
| rx_end_cnt | 112 |
| rx_datasuc | 35 |
| brx_err_agc | 0 |
| brx_err | 18 |
| nrx_err | 1 |

A later independently accepted callback establishes continuing RX
after the getter in this trial. It does not show no subtle side
effects, compare identical RF load, prove counter increment/clear
or exclusive beacon counting. The sample is from the vendor getter,
not the raw Linux accessor. MPDU and RX_END are MAC witnesses,
not proven BB-preamble indicators. More than two observed MPDUs
is consistent with traffic outside the callback filter or window,
not a measured causal mapping. LOCK_UNKNOWN; no native Linux frame.

## Rollback and evidence

W510 bench exit/status 0/0, D74API_SNAPSHOT_PASS,
D74API_RX_AFTER=OBSERVED, COUNTER_SEMANTICS=UNVALIDATED.
Independent monitor 815 beacons in 2442 MHz, zero kernel drops.
Full candidate digest was verified before and after the assay, no
persistent change. The original complete 16 MiB digest
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
was verified after restoring all spans. Original runtime/boot checks,
kernel log screening and UART free passed; monitor removed, original
managed interface retained channel 7. No MMC functional qualification.

Private evidence archive SHA256
b35979c646b40049e35f0620358bcbc28c1eeaf5c6a6e9752f75eab49a7a9a92;
26/26 files verified on W510 and Linvora. Independent replay on
Linvora passed. W510 qualification-20261204/d74api-idf;
Linvora research d74-sdk-api-audit/evidence. No private UART output,
network identifiers, vendor libraries or raw disassembly published.

## Next gate

A focused followup Codex audit (rc=0) permits one SDK-only reference
with two guarded getter calls, after first and second accepted beacons,
the second followed by a third accepted beacon within the same 400 ms
deadline. Require a strict rise below saturation in MPDU or RX_END
and otherwise stop as inconclusive; no additional calls or longer
window. A rising statistic cannot identify a BB preamble, nor qualify
the isolated raw load outside the getter's 41-read sequence: the
access semantics, possible latch/acknowledge/clear effects, and
rollover/saturation remain unproven. Native D74-B remains NO-GO
until safe, meaningful isolated measurement qualifies. No upstream PR.
