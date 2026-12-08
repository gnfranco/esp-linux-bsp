# D78-B paired native RX statistics (2026-12-08 UTC)

Kernel [49a9d9cbd178](https://github.com/gnfranco/linux/commit/49a9d9cbd17852ac7d29ef232bf55ef32a74cacf).

D78-A reference: BSP cfdc888fe73145e5bd8812477760ccb40b866cb9;
kernel D75-B2 baseline 9be0386b6a0b6a9f6425bf0584f366f9fd0ad1ec.
The physical SDK receiver qualified only one raw 32-bit BRX_ERR word,
0x20104314[9:0] (mask 0x3ff): raw 8, SDK 8, MPDU 11, four
accepted beacons. No native-packet or preamble claim.

Native design: default-off esp,phy-mac-on-rx-brx-observe-d78, requires
the full D75 chain. Independent four-byte region claim and mapping.
If either mapping is unavailable, no stat loads. One MPDU and one BRX
read in the existing late POST_WINDOW observation, exact D75 scope
and generation, BB witnesses and post-guard; explicit cutoff and lease
recheck between loads. Per-load times, read flags, validity, raw and
low10; exclude all ones. Same 125 ms slot, 1500 ms inverse reserve,
four-second local window, TX isolation, FE/route/power/COEX/BB inverse,
terminal quarantine. No new configuration write, no new hold or retry.
Mapping unmaps at exit, claims retained only past pin boundary.

Codex implementation timed out 124 after 300 s with driver/tests
produced. Reviewed actual patch and completed legacy D68 extractor
D75-only trap, strict parser MMC interleaving and review corrections.
Read-only independent review rc=0, SHA256
0310b78572d2fc9257b90d5789e5e20c5bebffbf5786e1493513c5e98d45c3ae;
driver safe under specified conditions, HOLD for two test gaps.
Corrected terminal identity/order and lease loss between loads while
local cutoff remained open. Added wrong terminal generation/order and
between-load lease refusal; mutation removing only the between-load
lease check compiled and failed the runtime assertion. No driver change
required for those review findings. Strict parser six groups pass,
including exact known asynchronous MMC line and rejection of other
interleaving; no MMC functional qualification.

Focused D68/D70/D70B2/D71/D72/D73/D75/D78 tests, D68C and prior parsers
passed; extracted D78 guard model in optimized and ASan/UBSan. Integrated
real nested model passed exact 126 old markers plus two
D78_PAIRED_OBSERVER_MODEL_PASS (128 total). D75 PBUS and frequency
mutations independently rejected. Strict checkpatch 0/0/0 (207 lines);
git diff --check both. Incremental XIP reused build-only
CFLAGS_ptrace.o=-mno-relax; no ptrace source modifications.
The first provisional build digest guard rejected a changed source;
the final build passed with exact input digest.

| Artifact | SHA256 |
| --- | --- |
| XIP | ed764667526a778b91afc1dba625032430ec681a14446a277619cc0cef83cff1 |
| Kernel padded | 26971cb19f38ba26a3e15d4a3da47c103dfcc3c25adf71db910b0760d0d5ee3b |
| DTB padded | ad2e4fd7e7fd084a00198ebb70603c735e44ab9df6886af101bb15dc762eb4b9 |
| Delta | ed3d39657e38012e17496d7ac6bde6d7bcd5b72c7ed861c6979a81360e2e86ae |
| Final package | 94b01868be4edb82ed9df5ad832da4802f10a447cff0d9215440c583cdbffde8 |
| Full candidate | acb97e0baa17c66939770e356f5f0ded00cf203fcf3c5011af128f03cf19c019 |
| Full original | 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494 |

DTB is exact previous D75 DTB plus D78 property. Delta reconstructs
identical candidate on Linvora and W510, original and spans verified.
Provisional transfer not flashed; final package has corrected parser.
Physical bench files private: W510 qualification-20261204/d78-native-brx-final;
Linvora wifi-first-20261127/d78-brx/native-impl.

Final Codex closure review rc=0, both specific gaps closed; SHA256
2857c12f830f97e23c7a05aac6d586e926d9d86d5e33bdd466f2bf300e1cb97d.

## D78-B physical paired observation — valid, inconclusive at zero

Generation 1, attempt 1. D75 BB exact 0/2/0, verified MAC disable
and analog restore; terminal clock reset required observed same
generation. TIMG0 PRE counts 262/262/263/263/262 (fresh).
Requested hold 200000 us; effective RX-worker elapsed 420993 us.
No descriptor control or buffer change (changed_ctrl=0,
changed_buffers=0, no-frame-evidence); LOCK_UNKNOWN.

MPDU observer begin 106816716125 ns, accepted end 106916734437 ns,
cutoff 106941716125 ns, local remaining at admission 2280599625 ns,
session remaining 36335 ms. One MPDU load at
106866733437..106866736750 ns returned word 00000000 (low16=0).
One BRX load at 106866742625..106866745937 ns returned
00000000 (low10=0). Inter-load gap 5875 ns; accepted end
24.981688 ms before cutoff. Both map=ok, read=1, valid=1,
pre/post guard=1, exact D75 BB witnesses. D75 result diagnostic-pass;
D78 parser produced:

```text
D75_BB_RX_MODE_DIAGNOSTIC_PASS BB=0/2/0 MPDU=ZERO low16=0 DMA=no-frame-evidence LOCK_UNKNOWN RX=UNVALIDATED
D78_BRX_INCONCLUSIVE low10=0 RX=UNVALIDATED
```

This qualifies the read-only mechanism and its safety guards,
not Wi-Fi functionality. Zero BRX_ERR is not proof of no preamble
or no BB detection, no LO lock claim. Do not retry the same
experiment to seek a positive statistic. Need an earlier
and independently validated PHY/BB event or source-backed
lifecycle map. No TX deliberately introduced; independent monitor
only establishes reference beacon availability, not absence
of RF emissions. No raw proprietary library or network identifiers
published.


## Recovery and evidence

All original backup and candidate spans, full physical digests before,
candidate verification, inverse writes and original full 16 MiB digest
PASS. Original kernel log screen, runtime, UART free; monitor removed,
managed frequency 2442 MHz preserved. Monitor captured 1589 beacons,
1590 received by filter, zero kernel drops. Bench/launch status 0/0.

Private evidence archive SHA256
f4baff6ba37d5cc736f1da4f54353500b58009b22315586c1b8c696cda09d657,
28/28 manifest entries verified at W510 and Linvora. Independent raw
terminal-dmesg replay with base 0x2f034000: D75 diagnostic PASS and
D78_BRX_INCONCLUSIVE low10=0 RX=UNVALIDATED. Replay with updated exact
terminal generation/order and MMC-line parser; no MMC functional claim.
No proprietary archive, raw disassembly, UART or network data published.

Next D79 directed audit for an independent earlier PHY/BB read-only
discriminant; only a validated specific S31 indicator in the receiving
IDF reference qualifies native observation. No speculative RFPLL/AGC,
PBUS, clock or tracking changes. No association, active scan, TX or
upstream PR. First native beacon remains outstanding.
