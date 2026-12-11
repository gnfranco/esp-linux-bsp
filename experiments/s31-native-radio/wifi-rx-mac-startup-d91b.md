# D91-B — physical MAC RX receiving reference (2026-12-10 BRT)

Kernel baseline `bafee86b626ce5b9d086d8270e1dcddd495d25ee`, BSP
`a1f210e03347f7beccef42bcd59c124124303cac`. No Linux or OpenSBI change.
D91-B read-only seven-word reference instrument, pinned ESP-IDF
`08e0d30a74ad0bfd5a34933142b80f45619ee410`. D91 ELF SHA256
`6bbd5e8a773bbd2c158b0d0b0af9e50473f373ccc4b66771b7136746cef769b3`.
Two Dec 9 trials failed on whole-hub USB disconnection, not qualified
RF evidence; original flash recovered and verified both times.
Dec 10 trial after hub power supply replacement: launch/bench rc=0,
3 validated ESP-IDF beacons, 574 external reference beacons, zero
monitor drops (observer rc=0). Seven stable guarded pairs at PRE and
POST_RX, all valid. PRE is after Wi-Fi start, not RX-disabled.
D68C, D70 route, D82 gain, D91 MAC validators PASS; independently
reran validator after W510 reboot, rc=0. No native Linux beacon.

| MAC address | ESP-IDF PRE | ESP-IDF POST_RX | native historical |
|---|---|---|---|
| 20104080 | 8805b000 | 8805b000 | 8005b000 enabled |
| 20104098 | 08280101 | 08280101 | 00280100 |
| 2010407c | 10000000 | 10000000 | 10000000 after D62.1 |
| 201040d8 | 0001c285 | 0001c285 | 0001e7c0 |
| 201040dc | 0001c385 | 0001c385 | 0001e7c0 |
| 201040e0 | 0001c385 | 0001c385 | 0001e7c0 |
| 201040e4 | 0001c385 | 0003c000 | 0003e440 D67 |

Only q3 changes in reference promiscuous transition (masked XOR
00020385, outside XOR 0). Other differences already exist at PRE.
Do not equate reference PRE with disabled MAC or assume causality.
Native historical values derive from earlier qualified D62.1/D63/D64/D67
profiles; not simultaneous same-phase reads. D90-C capacity-only
1700 advertised geometry gave no delivery. CTRL bit27 is named
hardware-beacon reload in the reference leaf; low format byte and
bit27 of 20104098 are distinct changes. No blind full word copying:
policy contains response/TX coupling; opaque table stores remain
unqualified. Gain and early BB lifecycle differences still unresolved.

Private W510 evidence:
`~/source/esp32s31-bench/qualification-20261204/d91-reference-new-power`.
SHA256:
- reference.uart: 8463f70d47b5c0d2e517a0a652a8efd085fffb9798a6de04d935b1a6d52dcbca
- bench-run.log: 64d8f2833327a0a24a276379a373cf19b1a4bda1687db0cfc0c77027ecc752b0
- usb-kernel.log: f90f1630d3912b91883977ce7ff4b92492bffd31d2bfa9c0fd7bdb96c9f6b8c4
- monitor-summary.log: 15aeb03bc800f3aa14dbc34027d3fe0885dc9d71b4d3e537c0f8a8a586d88667
- candidate full: 639479fb6a7b563c45273c502883b8389f6127a8ea00d3f88b6773ce701e26e6
- restored original full: 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494

Original 16 MiB digest, runtime and UART-free checks passed. No hub
disconnect in successful trial; power controls restored. This single
pass supports, but does not prove, the power-supply hypothesis.
Post-reboot UART by-id identity unchanged; USB path now 2-5.3, hub
2-5 instead of 1-5.3/1-5. Future guards must derive topology from
stable serial identity and check VID/PID, not fixed bus numbers.
Bench free, channel 7, MemAvailable 513924 KiB.

## D92 gate

Prioritize a minimal source-backed MAC RX-only delta on D90-C.
Separate the 20104098 low byte, format bit27, CTRL reload bit27 and
policy changes. Audit exact source semantics, ownership, downstream
guard dependencies and verified inverse before code or silicon.
Keep TX/PA clamps, FE sequence, DMA bounds, deadlines, fail-closed
reset-required behavior and full rollback. Do not copy mixed policy,
opaque HE tables, early reset/BB writes, or change OpenSBI baseline.
A diagnostic pass is not reception. No upstream PR until integrated.
