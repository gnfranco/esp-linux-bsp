# D61 MAC-on RX state observation

Apply `wifi-runtime-worker-mac-rx-state.dtso` after the complete D60 and
D59.1 profiles. The boolean `esp,phy-mac-on-rx-state-trial` defaults off
and requires both profiles. The baseline is kernel `2791dd898775` and BSP
`5fbce7e`, with the D60 physical pass and verified full 16 MiB rollback
recorded in [D60](wifi-runtime-worker-rfpll-channel7.md).

The two cached S31 `libpp.a` revisions match in the relevant state getter
instructions. Both audits also identify one production caller of
`hal_mac_get_txq_in_trig_flow_state` that uses one selected bit after
TX completion. The getter reads `20104cb4` and returns bits 31:24.
`hal_mac_rx_get_end_info` supports the other five new word loads. The
audit establishes no destructive semantics. The getter context is the
only evidence for treating these reads as non-destructive. The private
instruction audits remain private.

The trial exclusively claims and maps these six aligned four-byte MMIO
words in this order before the first MAC clock store:

| Address | Getter evidence |
| --- | --- |
| `20104e30` | RX end info |
| `20104e34` | RX end info |
| `201043bc` | RX end info |
| `201043b8` | RX end info |
| `201043b4` | RX end info |
| `20104cb4` | Trigger-flow state |

Existing D59.1 exact guards cover `201040a8` and `20104080`. The six
new words are separate from the existing 30-word expected array.
Claim or map failure releases the claims acquired by the trial before
any MAC clock store. Once a MAC clock store has been attempted, claims
and the DMA allocation stay pinned until external reset. CPU mappings
are released during teardown.

At `entry`, `active-first`, `active-second`, and `final`, the worker
takes two reads per word after the existing checkpoint checks and samples.
It runs the full joint guard before and after each pair, and checks the
live joint gate before each read. Each verified pair must agree and have
a value other than `ffffffff`. The 47,150 ms dwell and 4,000 ms joint
deadline are unchanged. Any failure stops observation and takes the
existing joint fault path before further stores. The existing final
inverse and full guard are still required. The MAC clock-off edge follows
complete joint success.

`S31_MAC_RX_STATE_WORD` records each completed pair with its stage and
address, up to 24 lines. `S31_MAC_RX_STATE` reports the number of fully
verified checkpoints and verified pairs, with `armed=0`. Success reports
`outcome=observed checkpoints=4 pairs=24`. The words are raw disabled-MAC-RX
observations with no expected values. They establish neither DMA idle nor
TX or automatic-response suppression, and carry no RF, lock, or reception
claim. D61 adds no RX enable, DMA arm, TX, response-control writes, queue
enumeration, or PHY sequence changes.

## W510 silicon result — 2026-12-05

The 300s Codex run reached its time limit after producing the implementation
and preliminary model. The outer validation corrected two model expectations
for pre-clock claim/map refusal: DMA is freed and the previous MAC RX survey
has not yet executed. These changes do not weaken MMIO, lease or terminal
pinning checks. Both independent optimized and ASan/UBSan exact extraction
runs passed all 52 groups each, including 33 D61 cases. Strict checkpatch
reported 0 errors, 0 warnings. Linvora-dev RV32 build used -j3, warning-free;
DTB differs from D60 only by the optional state property.

| Address | Equal raw reads at all four checkpoints |
| --- | --- |
| 20104e30 | 00000000 |
| 20104e34 | 00000000 |
| 201043bc | 00000000 |
| 201043b8 | 01c00128 |
| 201043b4 | 00000000 |
| 20104cb4 | 00000000 |

All 24 pairs matched, none all ones. Joint checkpoint guard counts were
2, 52, 67, 105, with 117 at the summary. D59.1 inverse completed:
12 commands, 2 clocks, 2 gates, 2 pulses, 2 samples, armed=0.
The D60 fixed channel 7 result repeated (2442 MHz, word=18b3333,
SDM raw=31666623, done-observed; not lock). Terminal owner returned 0,
all earlier physical markers passed and S31_MAC_RX_STATE_PHYSICAL_PASS
was present. Full candidate flash verified before boot, original image
restored by its full 16 MiB digest, original Linux runtime passed, eth0
present, CPUs 0-1 online, UART free, FINAL_STATUS=0. USB external storage
was not attached and not tested.

xipImage SHA256:
8bf55a82ced87a77c40c40edafc92322d3a8f48ef498c82f53c9de9ca62a8924

DTB SHA256:
55e8a3f2e102bd0f3a6b6be5ff3298b7f233d0e57f5ac990215d95fdfb69dc4d

Candidate full SHA256:
52eaf5574281f8581bfd448ab5a469f2cf2d54ed5a7c674845c30ec50ad8c04c

Original full SHA256:
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494

Evidence archive d61-evidence.tar.gz SHA256:
520c25fd3e9bb0f26b8ac918e321692bf8bb1318f31035de962622b932a08d6a

Private Linvora-dev research: wifi-first-20261127/runtime-worker-mac-rx-state-61.
Kernel checkpoint: `469f9632d67217a1432cfdbf67bab1935b54755b`.

## D62 next dependencies (source evidence, not qualified hardware)

External W510 monitor preflight captured three real beacons from its
associated AP on channel 7 without changing the managed connection; the
temporary monitor interface was removed. It corroborates beacon availability,
not S31 reception, total RF silence, control-frame attribution or HE coverage.
The private monitor evidence and D62 capture decision are archived in the
research directory above.

Both cached libpp.a revisions agree on the five LMAC instances q0..4 in
the stop and idle loops; the idle byte is vendor software state, not a
hardware fence. Both versions of ic_disable_rx only clear CTRL bit31
and return; mac_rxbuf_disable is empty. Do not release potentially live
DMA, gate active DMA clocks or infer global transmission suppression
from the sampled state registers. Independent TX isolation and a safe
finite terminal receive sequence are still prerequisites to RX enabling.
A terminal trial, if qualified, must pin allocation and claims until
external reset, never follow hardware pointers, never retry uncertain
stores, and preserve the original safeguards.

New corroborated layout evidence: get_sublen_offset starts at 56 bytes,
with optional extensions dependent on buffer byte43 bit7 and MAC format
register 20104098 bit23 (both HAL CSI setter and getter corroborate the
latter). Both versions of the production RX parser use the calculated
offset plus 8 for the frame pointer and extract low14 of the subheader
word plus status byte at +4. The restricted candidate frame offset is
64 only if CSI format bit23 and byte43 bit7 are clear and independently
qualified. The register has not yet been observed in the joint hardware
phase. Descriptor and subheader length semantics and FCS are not yet
qualified; never scan for frame-looking bytes. Next qualify the format
read together with response isolation; preserve the D50 explicit-layout
decoder. Its 13 synthetic tests passed again. No S31 RX frame or link
has yet been obtained.
