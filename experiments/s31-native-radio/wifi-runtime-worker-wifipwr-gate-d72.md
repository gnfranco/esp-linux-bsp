# D72 · Native WIFIPWR ordinary gate on qualified RC_SLOW route

2026-12-07 UTC. Kernel base feeed99e0807904a3078a43702073a485a756fc6; BSP base a066d625028dd97854bb65ee8584a900fe5b487d. The D71 control exercised the selector with both destination ordinary gates clear and received no frames. The pinned S31 ESP-IDF 08e0d30a74ad0bfd5a34933142b80f45619ee410 identifies WIFIPWR gate bit 0 at 0x2010f018 and selects the source before enabling this gate. This is a configuration comparison, not proof of clock edges at the destination.

## Isolated change and reversible protocol

Default-off opt-in (one overlay property), requires D71 and TIMG0, excludes COEX. PRE must observe fresh movement of periodic CALICFG1 within PRE under the retained D70-B2 timer guards. With RX disabled and FE released, route 0 -> 1 while gate 4; separately gate 4 -> 5 with unchanged route, force, map, MAC control, root/probe/power, FE. Verify exact paired readbacks; normal PREPARED verifies the last qualified gate lease, not either endpoint. During a transition, a scoped journal check under the bench mutex qualifies one exact endpoint and restores the normal callback on exit. Independent grant, owner, lease, RF, power, deadline, inventory and non-gate checks preserved. After verified RX disable gate 5 -> 4, then route 1 -> 0 before FE inverse. At most one independently guarded inverse from an actual known endpoint; fail-stop if unknown, no replay or second RX. No force, COEX, map, RFPLL, AGC, PBUS or root writes added. The single additional masked writel site is the ordinary WIFIPWR bit. No deadline extension; additional per-edge and post-enable sampling reserves (250/750 ms) based on D71 measured timing.

Correct the separate D70-B2 SAR2 refusal-only diagnostic by retaining its opt-in boolean from the original DT node at registration. The claims root device has no original of_node. No additional MMIO, altered deadline or action on the refusal path.

## Linvora QA / candidate

All 116 prior model markers (58 optimized, 58 ASan/UBSan) reproduced exactly, plus two new profile/SAR2 registration markers. D71/D72 extracted guard fault model optimized and sanitized, D68/D69/D70 extracted window/root/TIMG0 and SAR2 diagnostic, D65-D72 parser suites and reference decoder, strict checkpatch zero errors/warnings/checks, diff checks, RV32 XIP build PASS. The D72 parser rejects missing, duplicate, malformed or out-of-order pairs and requires exact gate endpoints 4/5/5 in PRE/POST_RX/POST_WINDOW, route 0/1/1, verified inverse before FE restore, bounded PRE liveness and all preceding DMA/TX-isolation checks. Source input hash set (25 files) verified before build and package; overlay DTB difference only one opt-in property.

XIP SHA-256 a4e0f414d32349d94894c15615335b893e60d295b1225f99e7b992e031904d44; kernel span cd860d049f06f84668ed7b0b09d77bb3b2cae3cbfca8b841cbec630b294715fd (4542464 bytes); DTB span 5e5af7d92076616216679662d5a86f29c8388b3b234dbc7742138a754cf4c429; full candidate 20196d9e9d48d1e8c18f54fe50484c184772e8722f0c0b5c3d7b017e87b93d8b; package d659b7d92ff9ffb5ee5565e3bcc21b341552be5613a3a3cc6594e43715365806 (118332 bytes). Delta reconstructed and byte checked on Linvora, independently reconstructed/hashed on W510. All builds/software QA on Linvora; W510 physical bench only.

## First physical attempt: controlled PRE refusal, no experimental store

Baseline and candidate full digest passed; SAR2/XTAL completed (8 commands, selector f7ff). The PRE D71 paired readback is valid and stable, route/gate/force/map 0/4/4/66660000, control 0005b000, FE forced off 4080ca50. All five TIMG0 values are valid (raw 00008381, count 263), but identical: live=unknown. The within-PRE movement guard correctly refuses D71/D72 at stage=d71-pre, outcome=fail-stop, FE release/RX/disable/FE inverse timestamps all zero. POST phases not reached. No D71/D72 stores or RX enable; this attempt does not test the gate or beacon reception. A single bounded identical-candidate repeat is justified after verified original restore because the fresh PRE sample can vary and the attempt never reached either experimental store. No guard/deadline relaxation.
First attempt RF witness: 2352 channel-7 beacons, zero capture drops. RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE, FINAL_STATUS=1. Evidence archive SHA f4de44e86645cc3d61fe355ffecd55652f53b5e42daad8df78991f3a3c9ee7ad, 27/27 manifest files checked on W510. The exact same package/digests were verified again before the bounded second attempt.

## Second physical attempt: isolated gate executed and restored

Same candidate. SAR2/XTAL passed; 51/51 D68 reads valid, LOCK_UNKNOWN. All 17 fields identical in PRE/POST_RX/POST_WINDOW except LPCON ordinary gate 4/5/5. Native RC_SLOW fresh periodic movement within all phases:

| Phase | CALICFG1 counts | Selector | Gate | MAC ctrl | FE |
| --- | --- | --- | --- | --- | --- |
| PRE | 262/264/263/263/263 | 0 | 4 | 0005b000 | 4080ca50 |
| POST_RX | 262/263/263/263/263 | 1 | 5 | 8005b000 | 4080c850 |
| POST_WINDOW | 262/262/263/263/263 | 1 | 5 | 8005b000 | 4080c850 |

All 11 pairs (seven route/phase + four gate) valid and stable, force 4, map 66660000, root 04000000, probe 0, power 40000000. Exact gate SET pairs have route 1, gate 4 -> 5, MAC disabled and FE released, all other words unchanged. RESTORE pairs gate 5 -> 4 with the same route/control/FE policy. Route inverse only afterward, 1 -> 0. Edge timestamps (begin/store/end, ns):

| Edge | Begin | Store | End |
| --- | ---: | ---: | ---: |
| D71 route SET | 112447560937 | 112502201562 | 112557658812 |
| D72 gate SET | 112557675562 | 112614501250 | 112671326187 |
| D72 gate RESTORE | 113434128687 | 113490278125 | 113545487687 |
| D71 route RESTORE | 113545491000 | 113600650375 | 113655736125 |

FE released 112403980250; RX start 112671346687; disable verified 113434121437; FE inverse 113655744000. Gate edges ~113.65/111.36 ms, within their 250 ms budget reserve. Requested 200000 us, worker elapsed 744262 us. Zero changed descriptor control words; zero changed buffers; no-frame-evidence. D72_WIFIPWR_GATE_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE, S31_MAC_RX_WINDOW_PHYSICAL_PASS, MASTER_TERMINAL_CAPTURE_RC=0. **This qualifies an ordinary gate configuration and its inverse, not clock delivery at destination, RFPLL lock, or native beacon reception.**

Independent channel-7 witness captured 2261 beacons with zero kernel drops. Original flash SHA-256 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494 verified; RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE, FINAL_STATUS=0. Final evidence archive SHA ba575919830cd55ebea64d41304caa94c75a8ca0d306597cdf3c707dee9d1f60; both attempts' 27/27 manifests independently verified on Linvora. Independent D72 decoder rerun on terminal-dmesg.log reproduced the physical marker and exact 15 counts. Raw network logs kept private. Kernel diagnostic correction 5cd10fe91f07001e0cae121856cc7d8636ebb104, D72 98cd4a6a8c46c4699c9c1222906c466ef6abf949.

## Next discriminating comparison

D70-A receiving ESP-IDF has selector 1, gate 7, map 66660000. D72 now has the same selector and map, ordinary gate 5, COEX clear, and no frame evidence. D69 separately qualified COEX (gate 4 -> 6 -> 4) but neither independently isolated gate trial yielded DMA/frame evidence. Audit D73 as a **single additional COEX bit** on the qualified D72 matched control (route 1, gate 5 -> 7 -> 5, followed by WIFIPWR and selector inverses), only if the pinned S31 reference/ownership review supports it. Keep distinct exact leases and independent guards, no simultaneous multi-bit store, no deadline relaxation, no speculative RF/analog writes or claim of delivered clock. If no discriminating gain, compare remaining operative PHY/PMU/BB/DMA differences against the receiving oracle rather than repeating gate trials. No upstream PR.
