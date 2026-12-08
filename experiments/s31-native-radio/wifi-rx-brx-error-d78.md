# D78-A — isolated S31 BRX_ERR observation (2026-12-08 UTC)

Native baseline 9be0386b6a0b6a9f6425bf0584f366f9fd0ad1ec;
BSP f6a22900e521e3f7902a05d1f25cce6ed2c159b0. D75-B2
diagnostic qualified BB_CFG 0→2→0, MPDU zero and DMA unchanged.
D76 residual observation partial, D77 clock changes NO-GO.

## Candidate and scope

Directed Codex read-only audit rc=0, private log SHA256
5463909139208d90b426a44f5ff4a2c4dc60407fe9bc1a9ec4532337e84eff95.
Exact S31 libpp.a(hal_debug.o) getter and dbg_read_rx_count
each load 20104314 once, mask 3ff, getter returns brx_err
at ABI offset 42. BRX_ERR physically changed 0→7 in D74
SDK-pair and was 31 in D74 raw-first getter. No exact S31
increment trigger, preamble/event stage, word access contract,
retention/rollover or saturation established; no upper flags
or stores identified for this word in inspected paths.
Avoid NRX_ERR 20104318: its high bits share fixed-error-code
configuration. BRX_ERR_AGC had weaker positive evidence.
No statistics clear/configuration writes, proprietary raw data,
deliberate TX, association, active scan or probe request.
Official SDK calibration can emit RF.

One isolated aligned read of 20104314 BEFORE explicit SDK getter
after accepted beacon 1; immediate official getter, existing
RF/clock/reset guards (0038e7ff, reset0) pre/post, callback count
1 throughout, original 400 ms window/20 ms margin and 1 ms
operation and adjacency bounds. Require nonzero non-ceiling
raw low10==SDK BRX and later validated beacon. No retry.
Source [d78/reference](d78/reference/README.md).
Native MMIO gated on strict reference and separate ownership audit.

## Linvora-dev build/QA

Derived only one raw load address/sampler name and log tags from
exact D74 raw-first source. Five synthetic parser test groups
passed including strict positive mask/field, mismatched and
zero/ceiling, absent later beacon, guard/duplicate/address/error,
completion margin. Incremental pinned ESP-IDF ninja -j3 passed;
original D68-C source byte-identical after build. Verified compiled
sampler has exactly one aligned load of 20104314 and no store.
Unchanged bootloader/partition/flash args. Both hosts reconstructed
and verified exact app delta and all spans.

| Artifact | SHA256 |
|---|---|
| Source | 12d479c08cbff2a877439ede2036514f360f52e0dda2acba08f192054e2cca86 |
| Parser | e9b1fc633f036df69d61707029f0a3f826471c9cd0bcc08d61d616d8d46cdf98 |
| Parser tests | 4975fe670e0cb686884bd3948b234ea280589a34f620e05f757f79b5fa01c569 |
| ELF | a09c1b7c86e7ff604ccf961563ce53e05f907086aaa9732fe9c400a44a73eb96 |
| App | 04e6957708c9b416f2a76af3b0fe422e2f301597fced331b02eb3fb23556f672 |
| Delta over D74 first app | 1f7c943f7657bcc570b89ed51cabb92ee267b6adc51c51a97cb9ceac4a2427c8 |
| Package | 8eb9766e5d226cd471b9a45383f41c4da10c67574004f938a1e3e858939733a2 |
| Full candidate | a8a703173f7474698d9147384cadbb922437e92778de5267497e0444ab751e36 |

## Physical reference strict PASS

Window 358108..758108 us. Four validated actual beacons:
434422, 536810, 639213, 741640 us. Four metadata rejections,
0 other mgmt, no saturation, flags channel/time/vectors valid.
51/51 PHY words and IDF route 1 verified. Raw 435003..435012 us,
word 00000008, low10=8. SDK call 435030..435068 us, ESP_OK,
BRX=8, MPDU=11, RX_END=11, DATA=2, AGC=0, NRX=0.
Raw-to-SDK gap 18 us; count exactly 1 both sides of both reads;
full clock/reset/RF guards valid. Three later accepted beacons.

```text
D78BRX_S31_BRX_ERR_RAW_BEFORE_SDK_PASS RX_AFTER=OBSERVED LOCK_UNKNOWN
D78BRX_NATIVE_LIFECYCLE=UNVALIDATED
```

This qualifies an empirical isolated word observation in the
receiving reference. It does not prove a preamble detector,
packet count, exclusive cause, accepted-frame delivery in Linux,
or RFPLL lock. Zero is inconclusive.

Monitor 931 captured beacons, 932 received by filter, zero kernel
drops. Original and candidate full digests before experiment,
candidate post-digest no change, full original restore SHA256
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494,
runtime and kernel log screen, UART_FREE and monitor cleanup,
launch and bench exit 0/0. Evidence archive
24a191c42d67fd6bee39e5cf4f9175945a43bd4e1f4d7fdd3926d99168b953c5,
29/29 verified both hosts; independent replay PASS.
W510 qualification-20261204/d78-reference-idf; Linvora
wifi-first-20261127/d78-brx/evidence. No MMC functional claim.
No raw UART, proprietary binaries or network identities published.

## Native next gate

Separate Codex read-only design audit completed rc=0 after
provisional raw trace, with independent strict replay/rollback
conditions now satisfied. Use a default-off D75 prerequisite
profile, separate exact 4-byte resource, one BRX read after
MPDU within same existing late bracket and 125 ms cutoff,
cutoff/lease recheck between loads; preserve D75 scope, 4 s,
TX isolation and all inverses. Pair valid only when both reads
and all guards/timing pass, including terminal D75 rollback.
No new write. Full real nested model, map/pin/refusal, parser
and legacy comparisons mandatory before native bench.
A positive BRX with MPDU zero is evidence of populated error
statistic only. A zero is inconclusive. No native beacon yet.
