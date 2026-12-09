# D91-A — native RX startup differential (2026-12-09)

Baseline kernel `bafee86b626ce5b9d086d8270e1dcddd495d25ee`, BSP
`0d817af18d9aadc6331f4f4c6a9e9277d60ff4e2`. D90-C physical
diagnostic passed but native RX remains unvalidated. No board action
in D91-A. Continue with the same OpenSBI baseline; official reset
homologation is a separate platform task.

Read-only Codex audit rc=0, SHA256
68827bc683405908509c144076cd6f948f59e466e57af2173172b7034048bf7d.
Pinned D82 receiving ELF SHA256
e0c28af7a4f3c3a441d3fd0f6e9bbe2e20ccfdfdfce09ffc1b9960a2cbc39a17,
matched ECO0 ROM SHA256
a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87.
Both pins reverified. Independent inspection confirmed the reference
reload-enable leaf and SDK debug-monitor register definitions.

## Source-derived startup differences

| Phase | Reference access/evidence | Native / gate |
|---|---|---|
| MAC reset / ROM ic_mac_init | RX disabled; PM-dependent writes to 0x20104cac and 0x2010d83c | mixed reset/PM, D90-A NO-GO |
| hal_init / mac_txrx_init | 0x20104de0 bit1 then poll bit0, mixed ACK/TX setup | handshake semantics not qualified |
| hal_init policy loop | four contexts 0x201040d8/dc/e0/e4, set 0x285 and clear 0x2440; additional q0-2 policy and address configuration | D64 policy baseline, D67 qualified only isolated q3 sniffer; do not copy mixed policy/TX setup |
| mac_rxbuf_init | DMA window, base, low format byte | D62.1 qualified native setup and software reload bit0 |
| mac_last_rxbuf_init | six groups of table stores, 0x20104120 masks, 0x20104098 bit27 | native lacks table programming; opaque table and enable semantics unresolved |
| late hal_init | 0x20104098 low bytes 1/1; hal_mac_set_rxbuf_reload_use_hw_beacon_enable sets 0x20104080 bit27 | native format 0/1, bit27 clear; independent exact reference leaf verified |
| chip_enable | wifi_set_rx_policy(0), address matching, then ic_enable_rx bit31 | native bit31 edge already qualified; policy/response coupling unresolved |

The masks and names above describe source-derived behavior, not a
public register specification or a physical receiving-state witness.
No evidence yet that reload bit27 controls first-frame reception.
D82 did not capture these words in its physical vector.

## Next D91-B

Prepare one reference-only read-only vector over the already qualified
MAC read subset (CTRL, format, policy), using the preserved D82
passive receiving reference and existing guards. Sample at explicit
known phases, without pretending that pre-promiscuous is before
chip_enable or RX-disabled. Do not copy opaque table writes. Compare
only defined/source-backed masks against the existing D90-C native
transcripts. If guards cannot qualify access, refuse. Keep the
reference's channel, window, frame validator, rollback, and all
radio setup unchanged. After source/test/build review, coordinate
exclusive bench access before a physical reference run.

The deep research suggestions do not override prior findings:
D67 already exercised the isolated hardware sniffer policy. Linux
interface monitor mode is not a substitute for native MAC setup.
SDK mem_monitor_reg.h has DMA_0 through DMA_3 master enable and
address-update fields, plus bounded record storage controls.
Wi-Fi master routing is unproven; absence of a log cannot establish
absence of Wi-Fi transactions. Monitoring needs a separate positive
control, known coverage and safe bounded storage/stop contract.
No speculative APM, BB_CFG or RF writes. No upstream PR.
