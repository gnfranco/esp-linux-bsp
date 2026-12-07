# D71 · Native WIFIPWR source selector only

2026-12-07 UTC. Kernel base 1f29a141523a9f9c5cbaad467741c77c5c4592df; BSP base 2877a9612bc5b644f3a9288a275c3c267956c208. The D70-B2 independent RC_SLOW liveness prerequisite was met; D71 requires **fresh within-PRE movement**. Follow the D71 source-specific audit, pinned ESP-IDF 08e0d30a74ad0bfd5a34933142b80f45619ee410. No WIFIPWR delivery or RFPLL lock claim.

## One additional owned bit

Default-off, requires TIMG0/root/route snapshots and existing RX release/sniffer dependency chain, excludes D69 COEX. Ordered exact full selector endpoints 0 -> 1 -> 0 at 0x2010f00c (bit 0 only, OSC_SLOW). No gate, force, state map, analog, RFPLL or root writes added. Paired guards check actual MAC control, FE and full LP policy, pinned owner and clock lease, PREPARED state map, RF and DMA/inventory. Require 500 ms inverse reserve beyond the existing 201 ms allowance, without lengthening deadlines. On a bad POST_RX sample, go to guarded disable immediately; independently requalify at most one inverse. If uncertified, fail-stop/external reset, never a blind store or second RX window. Existing pre-RX and D70B2 base profiles remain unchanged.

Build on Linvora-dev only: 116/116 legacy optimized and ASan/UBSan markers, D68-D71 extracted models and D65-D71 synthetic parsers, strict checkpatch zero errors/warnings/checks, diff checks, XIP build and source hash matching. Overlay diff is one opt-in property. XIP SHA-256 33190a4b531510c5b74dd21166979ca1dd2ca880db89940d5200a0f5b2a1e2c5; package SHA 7478fbe08ce803a8cc75b3e6b590a3477a0ebdf4029878f3bbff7722c7e326d6; reconstructed kernel span SHA 9418608b01bc4c3e9efd87ca5f920538b2f77b2c4d00dc8695c5353bfd98f6ce, DTB dc28b9eb4a0eeb0b790ae274a4ab2daedc1b6a35e4d063b164aaed169070a0c3, full candidate 6a47d84e204c4efae4892a4bbaee2b5bdc16f14ba3dea52e1d073047511b71ad. Delta reconstruction independently verified on W510. No build on W510.

## First physical attempt: abort before RX

Original and candidate full digest verified. SAR2/XTAL preexisting restore refused with 8 commands, selector expected ffff and route 2004. POST_CAP-to-terminal marker 422.426 ms compared to local 400 ms budget. This is correlated with prior failures, not exact proof of predicate. No D71 store occurred. No relaxation. The earlier opt-in failure-only diagnostic was absent: source audit shows the retained claims root device has no original of_node, whereas worker registration takes the original DT node. Correct in a later diagnostic-only change by retaining a boolean at registration; no new MMIO. 1,557 external beacons, zero drops. Original flash, runtime and UART-free restored; FINAL_STATUS=1. Evidence archive SHA 38aacd6c25969a73cc086354e0aa8b29360661cd555599d07d06d3ab789ac5ec, 27/27 files reverified Linvora. One bounded repeat of exactly the same candidate (same hashes, guards, timeouts) following complete restoration.

## Second physical attempt: D71 verified

SAR2/XTAL completed (8 commands, expected selector f7ff). Both D71 stores attempted and verified, with all seven pairs stable (18 sampled fields per phase/edge pair, 9 words per pass, plus guard accesses). The fields are route/gate/force/map/MAC ctrl/root/probe/power/FE. Gate, force and map always 4/4/66660000. Root/probe/power always 04000000/0/40000000.

| Phase/edge | route | MAC ctrl | FE |
| --- | --- | --- | --- |
| PRE | 0 | 0005b000 | 4080ca50 |
| SET before/after | 0/1 | 0005b000 | 4080c850 |
| POST_RX | 1 | 8005b000 | 4080c850 |
| POST_WINDOW | 1 | 8005b000 | 4080c850 |
| RESTORE before/after | 1/0 | 0005b000 | 4080c850 |

SET begin/store/end ns 105882589562/105934149875/105985799562; RESTORE 106719419750/106772627187/106825438687. FE released 105842056875, RX start 105985813750, disable verified 106719412125, FE inverse 106825446375. Paired guard intervals 34–47 ms; set and inverse each ~103–106 ms. Five valid periodic results per phase: PRE 263/262/262/263/263; POST_RX 263/263/263/263/263; POST_WINDOW 264/263/263/263/263. Independent liveness within PRE, not inferred from different phases. 51/51 D68 reads valid; LOCK_UNKNOWN. 200000 us requested, elapsed 716426 us. Zero changed descriptor control words and buffers; no frame evidence. D71_ROUTE_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE, S31_MAC_RX_WINDOW_PHYSICAL_PASS, MASTER_TERMINAL_CAPTURE_RC=0. This qualifies the gated source selector configuration and exact inverse, **not** clock delivery or native beacon reception.

Independent channel-7 RF witness: 1,907 beacons, zero capture drops. The original 16 MiB SHA-256 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494 verified after rollback; RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE, FINAL_STATUS=0. Final evidence archive SHA 35a4ea72e0b97a24eab619fbaf5ff92a2213485abe57fe692fff3c0ca0859c6d, all 27/27 manifest files verified on Linvora. Independent D71 validator rerun over terminal-dmesg.log reproduced the physical marker and all counts. Raw logs remain private. Kernel commit feeed99e0807904a3078a43702073a485a756fc6.

## Next discriminating trial: D72 WIFIPWR gate

D71 is a qualified matched control. Stage exactly route 1 with gate 4 and live source, then add only the guarded WIFIPWR gate bit 0 (4 -> 5), COEX disabled, full force and state policy unchanged. Require exact full endpoint and independent guard incorporating a separate WIFIPWR gate lease; the existing PREPARED predicate must not be weakened. Verify RX disable, then gate 5 -> 4, then route 1 -> 0 before FE/sniffer inverse. Preserve the native 200 ms requested window, DMA/frame admission, external channel-7 witness, rollback and evidence. The readback is a request/configuration observation, not proof of clock edges at destination. No direct RFPLL lock bit and no native beacon yet. No upstream PR. Consider the diagnosed SAR2 failure-only DT boolean correction separately without added accesses or relaxing the 400 ms pre-RX guard.
