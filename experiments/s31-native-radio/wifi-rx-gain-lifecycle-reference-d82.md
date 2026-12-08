# D82-C — passive receiving-reference RX gain lifecycle witness

Baseline BSP 21be0e8d5a7e13d3e00784b2d96b0f510c82c828; native kernel
49a9d9cbd17852ac7d29ef232bf55ef32a74cacf. [D82-A/B source and
feasibility](wifi-phy-gain-index-consumer-d82.md). Reference-only:
do not copy the resulting values into native Linux.

## Diagnostic design and QA

Pinned S31 SDK 08e0d30a74ad0bfd5a34933142b80f45619ee410.
Codex CLI isolated implementation, retry after non-git directory
trust refusal; rc=0. Existing D68 and D70 passive channel 7,
400 ms window, 17-field vectors, beacon decode/validation and
callback accounting kept unchanged. Replaces D78-specific raw
BRX and SDK statistics sampling (avoids multiple new objectives).
No new MMIO or PHY/tracking calls. Named linked `phy_param`
508-byte, word-aligned writable DRAM object, +2 byte,
+0x120/0x121 bytes, +0xa4 bit9 only. Two immediate volatile
tuples during PRE after setup/readbacks and before RX enable,
and once while accepted beacon count exactly one on both sides.
Pair duration <=1 ms, end strictly before deadline minus
20 ms; second accepted beacon strictly after sample and before
deadline. All exact tuple comparisons internally, input byte
reported only as equality to default bf, flag masked to bit9.
Paired equality cannot exclude intervening writes or provide
atomicity. Refuse mismatches, bad timing, invalid count/index,
missing second beacon. Marker is possibly retained software
completion, not fresh calibration, actual gain RAM content,
effective AGC, or RX causality.

Nine focused parser groups PASS (initial negative fixture failed
at earlier guard, corrected fixture without relaxing validator).
D68/D70 validators unchanged and passed previous physical capture.
Incremental Linvora-dev ninja -j3 PASS, original reference source
restored after build. Linked ELF verifies symbol 2f010c98,
508 global OBJECT in writable .dram0.data, aligned. Disassembly
confirms exactly three byte loads and one aligned word load,
masked bit9, called twice by sample_gain; no new MMIO.
No proprietary binaries or disassembly published.

| Artifact | SHA256 |
|---|---|
| reference.c | efccc7f281e1c20ca627678c9974050fb714b092ff1aabc37063229302374a45 |
| validate-d82gain.py | 5b2136b7abceb5e2e0e6195dfecabc6c8896efb2b64bc0004c230837283d9306 |
| test-validate-d82gain.py | a0a2df0e3101a788bfa8415f098d18bd5d1f6af6136f6a722533c65d4a0716cb |
| ELF | e0c28af7a4f3c3a441d3fd0f6e9bbe2e20ccfdfdfce09ffc1b9960a2cbc39a17 |
| app (685504 bytes) | b2ef562f5832748ef90fa4dd25710bba3d9fbdb1e034d9b807ca53708d9f7aaf |
| Delta over D78 app | 4f25de7290ce4661df57ac3c902ed68650b454953c2f6cd73ec9f440b3660ee6 |
| Transport package | c98d0461881bf68700300238f61895c46ebce30565bc5bd529605d598ce62024 |
| Full candidate flash | 27ba8e1987ca3a70d38774a1e5fb4db226622be79671164def9f38001ffa4210 |

Bootloader, partition table, flasher args unchanged. Reconstructed
delta using host bspatch and independently via lightweight Python
patcher; complete spans and candidate verified on Linvora. W510
validated transport, backup, delta, all spans and full candidate
against Linvora manifest. Reuse existing qualified shutdown/sleep
inhibitor, RF monitor 2442 MHz and full digest restore script.
No association, active scan, probe request or deliberate TX.
Official calibration may emit RF; independent beacon monitor
does not establish absence of transmission.

## Physical result

Strict physical parser PASS:
D68C_BEACON_RX_PASS count=2, D68C_VECTOR_PASS LOCK_UNKNOWN,
D68C_REFERENCE_PASS, D70_IDF_ROUTE_PASS 1/1/1,
D82GAIN_PASS sampled_agreement bit9=1 default_match=1
indices=75/71 generation_completion_marker_may_be_retained
lower_index_nonbootstrap.

| Field | PRE | LIVE |
|---|---:|---:|
| Begin (us) | 391577 | 484998 |
| End (us) | 391588 | 485005 |
| Duration (us) | 11 | 7 |
| Inner pair | equal | equal |
| Input byte default match | 1 | 1 |
| +0x120 | 75 | 75 |
| +0x121 | 71 | 71 |
| +0xa4[9] | 1 | 1 |

Setup end 391528 us, channel 7/secondary0/promisc0; PRE
finished 2 us before enable at 391590 us. Window
393838..793838 us; two accepted beacons 478621/678833 us,
before/after one, phase equality exact, 2 metadata rejections,
0 other management, no saturation, timing/vector/channel valid.
Second beacon after LIVE by 193828 us, deadline margin 308833 us.
Disable 795019..795296 us.
Actual reference tuple is not 79/79 bootstrap, marker set in
both samples. D82-A exact source maps a0=71 and a1=75,
implying leaf-derived values 70,70,71,75+80=155 if applied
from that tuple; native bootstrap values 78,78,79,159.
These are derived configuration values, not a physical readback
of those registers or proof of the active gain RAM contents.
Do not program the reference indices alone: a shorter bound with
a uniform bootstrap table would not reproduce calibrated gain.
No native RX/beacon/LO lock proof.

Candidate full digest and post-capture unchanged-digest PASS.
External monitor 1010 beacons, zero kernel drops. Original
16 MiB flash restored and full digest
`552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`
verified, original runtime and fault screen PASS, UART free,
monitor removed and managed link back on 2442 MHz. Both bench
and launch status 0. 29/29 private evidence files verified W510
and Linvora; independent D68/D70/D82 replay exactly PASS.
Archive SHA256
`d1a67ee2bacab4e4417bc4f66635e2898076588ee68ed72a4934b3e4a2f1157e`.
W510 `qualification-20261204/d82-reference-idf`; Linvora
`wifi-first-20261127/d82-gain-source/reference-evidence`.
No raw capture, network identifiers, proprietary code or
calibration table published.

**Next D83:** trace pure gain generator separately from hardware
calibration and gain-memory writer. D82 establishes differential
software state, not permission to change native PHY controls.
Native kernel remains 49a9d9cbd178. No upstream PR.

[Reference source and parsers](d82/reference/README.md).
