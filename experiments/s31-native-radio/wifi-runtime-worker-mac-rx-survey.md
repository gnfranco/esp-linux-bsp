# D57 S31 read-only MAC-on RX survey

D57 is a separate default-off opt-in layered on the complete validated
[D56.1 profile](wifi-runtime-worker-mac-clock.md). Add
`wifi-runtime-worker-mac-rx-survey.dtso` after the D56.1 overlay.
D57 requires that profile in the same lease and reserves its existing
7 seconds and 43.15-second dwell; it changes no clock sequence, DMA
write, TX control or RX enable/reload. It is not a receive profile.

After all 18 phase-2 clock-on pairs qualify (including cAC transitioning
to 0), read twice in this order:

| Address | Corroborated read context |
| --- | --- |
| 2010401c | Fourth BSSID high word, bit31 set/clear by HAL |
| 20104078 | Fourth MAC address high word, bit16 set by HAL |
| 201040e4 | Fourth RX filter context and sniffer control word |
| 201040a8 | RX end state [31:16] and end info [7:0]; idle semantics not established |
| 20104c40 | Sniffer selector-0 control |
| 201040fc, 20104100, 20104108 | Sniffer selector-1 RMW filter controls |
| 20104c70 | High descriptor address window (reuse D52 claim, no duplicate reservation) |

The two cached S31 libpp.a revisions SHA256
1fe72c9b13813c30b5016055e2d3f374fd82a05fdab4d56aefcc7ea82d51dfec
and 7d64d8c2287d303b0dbe7fa66869d14a5ce604380ab6f1736e619e92a0e5d2e2
corroborate the HAL RMW/read operations; no binary blob is executed.
Source functions: hal_mac_set_bssid, hal_mac_clr_bssid,
hal_mac_set_addr, hal_mac_set_rxq_policy, hal_sniffer_enable,
hal_sniffer_rx_set_promis, hal_mac_rx_get_end_state,
hal_mac_rx_get_end_info, hal_mac_rx_get_last_dscr. ic_set_mac and
ic_set_rx_policy_ubssid_check bound q<=3; hal_mac_rx_set_policy
independently bounds q<=2. Ordinary queue init only establishes q0–4,
not complete hardware queue coverage.

Each new word uses exclusive four-byte claims before clock transitions,
except c70 already claimed by the D52 address window. Reuse that mapping.
Both samples must agree and exclude all-ones; raw values are not new
write operands. If a pair is unstable but the original guard remains
live, continue only the already-qualified MAC-off edge. Loss of
ownership, grant or deadline blocks the edge. All original D56.1
72-pair checks and the three stores remain exact; leave DAC/MAC off and
pin allocation and claims across the terminal reset. No D57 writes.

Log nine `S31_MAC_RX_SURVEY_WORD` lines (addr, pair and stability) and
`S31_MAC_RX_SURVEY outcome=stable` on success. A failed or skipped survey
is not a physical PASS. Verify full original flash digest and Linux
runtime following every physical attempt.

## Next RX decision

Vendor hal_mac_rx_enable/disable manipulates CTRL+080 bit31; bit0 reload;
hal_mac_rx_set_base stores +084; last pointer is low 20 bits of +08c
combined with high 12 bits of +c70. +0a8 is a candidate end-state
observation, not a proven idle encoding. The RX-disable leaf does not
wait for drain. Clear enable, stable next/last and NULL tail alone cannot
prove DMA idle. No global ACK/CTS/BA/trigger response disable has been
identified. Five zero queue words, cA0=0, context address flags and
sniffer filters do not prove global response suppression.

D57 complements the previously qualified D52 base forward/inverse
while MAC off. Before enabling the finite list, qualify MAC-on base
encoding, response isolation under RX clocks, safe DMA shutdown, and
LO frequency/lock; verify actual descriptor writeback and raw metadata
layout, then use the D50 host decoder. Do not infer frame capture
from the survey. Private audit: runtime-worker-mac-rx-57/d57-rx-next.md.

Physical status: PASS, including original flash and runtime restoration.

## Independent software qualification

Codex reached its 300-second timeout after saving the audit and initial
code. Outer review corrected the duplicate c70 claim and added exact
model overlap and profile-gating checks. Optimized and ASan/UBSan models
both passed all 36 MAC-clock/survey cases and prior regressions. Strict
checkpatch 0 errors, 0 warnings, 0 checks. XIP RV32 incremental build on
Linvora-dev passed; DT diff only the survey property. W510 package and
candidate full-flash digest verified before boot.

Candidate xipImage SHA256:
51cddcb71492fe78dafefdc93272346c751459d037b617ba66dadce3ac55907e

Candidate DTB SHA256:
d9488715d822f08e8e1b64d6ea3f5bf76567dbe3aff95b7b3bae5a42d425a709

Candidate full SHA256:
b49195518c05048a1c9cadaf84040641fc88285c595b82086646ab9e69041804

## W510 silicon survey — 2026-12-04

All preceding physical markers, D56.1 exact 72 pairs/three stores, and
S31_MAC_RX_SURVEY_PHYSICAL_PASS. Measured repeatable raw pairs:

| Address | Both samples |
| --- | --- |
| 2010401c | 00000000 |
| 20104078 | 00000000 |
| 201040e4 | 0001e7c0 |
| 201040a8 | 00000000 |
| 20104c40 | 00000000 |
| 201040fc | 87800000 |
| 20104100 | 87800000 |
| 20104108 | 87800000 |
| 20104c70 | 2f000000 |

S31_MAC_RX_SURVEY outcome=stable; D56.1 terminal clock marker
outcome=observed attempted=3 verified=3 restored=0 cac_changed=1.
A raw zero end-state is only a disabled-RX baseline, not a drain fence.
Terminal DMA pin retained, no RX arm, no RF/ACK claim. Next: exact
MAC-on base forward/inverse without enabling RX; independently verify
response isolation and DMA ownership contract.

Original full 16 MiB flash digest verified after rollback:
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.
RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE,
FINAL_STATUS=0. Linux CPUs 0-1 online, eth0 present, USB root present;
external USB storage not attached/tested. Evidence archive SHA256:
34e1869f57585d96396302cc4121d82066d49805caf5b1225ad7a45284376461.
All 14 evidence files independently hash-verified on Linvora-dev.

Kernel checkpoint: `dc00637a28ed4b2481d6e970b097f0ce3920669e`.
