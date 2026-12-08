# D79 — read-only earlier PHY/BB observation feasibility (2026-12-08 UTC)

Baseline D78-B kernel 49a9d9cbd17852ac7d29ef232bf55ef32a74cacf,
BSP c649e3663308b2eb2f3952b6ed45d58ba62ae0e5.
Guarded native BRX_ERR=0 and MPDU=0, DMA unchanged;
D78-A receiving IDF reference raw BRX=8 / SDK 8, MPDU=11,
four accepted beacons. D78-B zero is inconclusive, not PHY
preamble evidence; no native beacon.

Directed Codex CLI read-only audit D79-A rc=0, log SHA256
6528c39f31bd73b1e6a852731533d3097ec75b562d3e4a358e285f97caac149c.
Pinned SDK commit 08e0d30a74ad0bfd5a34933142b80f45619ee410;
D78-A ELF SHA256 a09c1b7c86e7ff604ccf961563ce53e05f907086aaa9732fe9c400a44a73eb96
matches build provenance. Existing D74 physical ECO0 ROM source
read is code evidence only, not behavioral MMIO measurement.

## D79-A gate: NO-GO for physical new sampler

| Candidate | S31 evidence / missing contract |
| --- | --- |
| CCA metric | phy_get_cca sign-extends 0x2010701c[7:0]; no proven packet detection, persistence or safe owner. |
| CCA pair | phy_get_cca_cnt loads 0x20107c5c[26:0] and 0x20107c60[26:0], rereads bit 27 of 0x20107c5c; phy_set_cca_cnt separately updates 0x20107c58. Unknown trigger, ordinary-RX arm, bit 27 meaning, latch/consume, reset/retention. No setter invocation. |
| RSSI | phy_get_rssi uses 0x20107050 and 0x2010706c[15:8], known native samples previously identical; update trigger/hold time unknown. |
| RX signal power | three resolved direct calls to phy_get_rx_sig_pwr in phy_xtal_duty_cal, non-leaf getter calls before reads; no passive read-only contract. |
| Clock and LO | D77 differences tied to shared calibration/bring-up; programmed gates not effective leaf-clock delivery; RF calibration done already high, no proved RFPLL lock. |
| COEX independent mux/divider | 0x2010f008[3:0] source, [15:4] divisor defined R/W in S31 modem_lpcon_reg.h and separate PERIPH_COEX_MODULE modem_clock.c path; no causal ordinary RX grant dependency proved. D73 tested shared gate, not separate source. |

No new MMIO, no physical repeated experiment. Candidate requires actual
beacon-correlated receiver validation after proving safe read semantics.

## D79-B offline lifecycle target

Trace the existing D78-A ELF and qualified ECO0 spans for CCA pair
control/data accesses along chm_phy_change_channel.constprop.0
(0x400307e0), wake, ROM ic_mac_deinit, phy_change_channel,
phy_chip_set_chan (0x400118d6), AGC disable/enable, ROM ic_mac_init;
wifi_set_promis_process (0x400174aa) through wifi_hw_start and ic_set_vif.
Test hypothesis: normal passive RX arms and retains pair without
diagnostic setup. Resolve real direct or indirect crossings and missing
ROM bodies; distinguish static call reachability from hardware trigger,
read side effect and retention. No speculative state change.

### D79-B offline outcome

Codex rc=0, log SHA256
5ccf853923737c0cc3656a0bb3dcc8659afd20543bd8c1449b4d8fc985c33d0e.
ECO0 source words SHA256 3809e2030ddd0f9c7419f4b6275e2c11e7bbac33062dfbe52a429259ee34a56c;
7 ROM body manifest entries verified, manifest
fda05e8e84d7c7d21bd81b6a6f4e486308d6440007d189077c50ddbaf963046e.

Setter dispatch 2f801658 -> 2f8256cc, getter 2f8015bc -> 2f8256fa.

| Instruction(s) | Word | R/W | Mask / effect |
| --- | --- | --- | --- |
| 2f8256d0, 2f8256e4 | 20107c58 | R/W32 | low 27 replaced, upper bits preserved |
| 2f8256ea, 2f8256f4 | 20107c58 | R/W32 | conditional OR 18000000 if second argument nonzero |
| 2f8256fe | 20107c5c | R32 | 07ffffff count output 0 |
| 2f82570c | 20107c60 | R32 | 07ffffff count output 1 |
| 2f825714 | 20107c5c | R32 | 08000000 returned as Boolean |

No explicit call/tail call to those entry/body addresses in pinned ELF,
no direct literal pointers in allocated sections or confirmed ELF accesses
to the three words. This is negative evidence limited by missing ROM
and indirect edges, not proof that the hardware cannot arm autonomously.
Distinct 2010705c bit 26 writes in phy_bb_init/phy_reg_update_new are
not in CCA block; phy_get_cca accesses 2010701c separately.

Channel retune calls wake, ROM ic_mac_deinit (400307f4), phy_change_channel
then ROM ic_mac_init (4003080e), pm_wake_done. AGC disable/enable at
40011936/400119b2, indirect RX comp and TX gain callbacks resolved;
neither establishes CCA access. Promisc enable at 400174d4/400174e4
calls wifi_hw_start/ic_set_vif; hal_sniffer_enable at 201040e4.
OSI PHY enable callbacks resolve to esp_phy_enable_wrapper; conditional
calibration, BB init, wake or retention. Missing ROM phy_reg_init,
phy_bb_agc_reg_update, AGC and MAC/PM bodies remain. Disable reaches
ic_set_vif then wifi_hw_stop and MAC deinit/sleep. The counter trigger,
bit 27 semantic, reset domain, read effects/coherence and retention
remain unproved. **NO-GO physical CCA sampler.**

Narrow next evidence target: shared ROM ic_mac_deinit (2f800d98) and
ic_mac_init (2f800d9c) dispatch targets, bounded code prefixes and only
relevant immediate callees. No invocation or peripheral access.

## D79-C physical mask-ROM source probe — PASS (not RX)

Reused D74's qualified original-Linux reader with only two pinned S31
entry addresses in esp32s31.rom.pp.ld and 128 aligned words per decoded
direct JAL x0 target. 4 KiB O_RDONLY/PROT_READ mappings only, fixed
[2f800000,2f850000) ROM bound, double stable reading, ECO0 chip 0x20,
10 s child alarm, no ROM routine invocation, peripheral/SRAM data
access, configuration write, RF calibration, TX or flash write.
The 512-byte windows are bounded code prefixes, not a declaration
that adjacent functions belong to the requested routine.

Compiled statically on Linvora with existing GCC 14.1.1,
-march=rv32imac -mabi=ilp32 -static -Os -Wall -Wextra -Werror -s.
Passed original Linux profile (CramFS RO, two harts, eth0, 6.18 RV32),
same boot ID, kernel fault screen, target payload digest, temporary
RAM upload cleanup, UART_FREE and run status 0. No fresh full flash
digest, no monitor RF or USB storage qualification claimed: flash
not touched.

2/2 dispatches and 256/256 paired words valid:
ic_mac_deinit 2f800d98 -> 2f82c2f0; ic_mac_init 2f800d9c -> 2f82c294.
Independent parser verified all 262 records, exact JAL target, order,
bounds, chip/ECO, completion and equality of 105 overlapping words;
five synthetic positive/negative groups passed on Linvora.

| Artifact | SHA256 |
| --- | --- |
| Reader source | aa020264d892fdc8542aee0d3b7deeeeb2ad252054c8a41d08c74024808226c9 |
| Reader ELF | a02e2e405d0253a50eaaf984bfb470f9123aa7ec8a07328b8938e2f0fc9c65f1 |
| Reader gzip | 82a47bc939e518cd99327bffdab3e7a730561ea7cc3efe90277f6602e9e83100 |
| Evidence archive | 23c75497fc2ca604fb4f99c18868af872b4afecaeaf1215db170cda993760664 |
| Source words | d66e1978d2e7e1fcd6c67eb9a813b0bc5f33c004ce2abf19c7f6f97ff5c6c453 |
| Body manifest | f81c359979ba7061154d93be16e0e829fe3ea5a68b2e141c7d241680cb5577d9 |
| Strict parser | 980c5299526f76ea0b847b17ff4add6efe759090bf7db34b8cd819d03c5b6c40 |
| Parser tests | acaffc3a0cd745bb1390f2fd16f25ce2572c2fd32b2346361583b2a240141915 |

7/7 private evidence files verified both hosts; independent replay PASS.
W510 qualification-20261204/d79-mac-rom; Linvora
wifi-first-20261127/d79-mac-rom. Raw UART, ROM body bytes and
disassembly are private; publish only source reader, parser,
tests, semantic summary and digests.

### D79-C semantic analysis of two MAC bodies

Codex read-only rc=0, log
3901405096c8c0fe3a16905e5d1833ec8aeefd202292cb9c69c0bdbe4d860ef4.
Fresh source verified independently; executable boundaries:
ic_mac_init [2f82c294,2f82c2f0) 92 bytes, leaf, returns zero;
ic_mac_deinit [2f82c2f0,2f82c396) 166 bytes, returns zero.
No reachable edge into the adjacent bytes after boundary.

* Init: two RMW32. 20104cac clear 00f11000 on conditional PM RAM
  flag path, otherwise 00ff1000; 2010d83c writes
  (old & ffe1ffff) | 00080000, field [20:17]=4.
  g_pm_ptr base flags at byte offsets 0e, 0f, conditionally 472.
* Deinit: 20104cac only direct MMIO; reads bits 14 and 13 into RAM,
  conditional polls bits 13:15 (0000e000), OR 00ff1000, second poll.
  RAM counter increment and pp_wdev_funcs indirect callbacks resolved
  by pinned ELF wdev_funcs_init: +4d0 pm_is_twt_start (2f800f08),
  +458 hal_mac_deinit_twt_tx (2f800d48). Their bodies not yet recovered.
  Direct helper 2f8036b8 (args 20,5) existing qualified source,
  cycle-counter reads and one RAM load only, no MMIO or calls.
* No direct CCA access, reset, ownership or retention evidence; no
  passive CCA GO. Next narrow source targets if CCA path pursued:
  those two callbacks and phy_reg_init (2f801628), but even recovering
  them does not establish hardware update/latch/retention semantics.
* 20104cac is already covered by Linux D54/D58 inventory. D78 raw
  0000e000 MAC off and 00000000 MAC-on. 2010d83c is a new concrete
  S31 lifecycle lead, not a proven RX dependency. D80 directed audit
  for bank/clock/ownership semantics and read-only receiving reference
  feasibility; no write, no new physical sampler unless qualified.

Deinit prefix SHA256 cf407bc83c261d2a66464b83a2ddbc50b15ea01409c355521a403b9f535f614a;
init prefix 186575fec41f38dd60f277dd69199e02b8880664cf70b3415efb7051839025f4.
S31 PP symbols dc2ea057abcbca747484ed86fe414952dfc5d4036e6347d7bdee08bce9e09ee5;
PHY symbols 748c4e0f5025669eee634d65db18d9d82837d1c7fa48c35381aead1cc9a99edf.
Saved delay helper binary
6fb2e9164103c585a842f9bd248fe4d03d33f4649c5842a135b751be50b3234e.
