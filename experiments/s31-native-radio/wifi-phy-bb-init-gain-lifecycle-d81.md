# D81 — exact S31 PHY/BB initialization source and RX gain lifecycle (2026-12-08 UTC)

Native baseline kernel `49a9d9cbd17852ac7d29ef232bf55ef32a74cacf`;
BSP `8a673758085715d6e5c14a7a96e06be22ac562c5`. D78-B valid MPDU=0,
BRX=0 and DMA unchanged; D78-A receiving reference MPDU=11, BRX=8,
four validated beacons. D79 CCA and D80 MODEM_PWR remain NO-GO.
No native beacon or proved RFPLL lock.

## D81-A — directed receiving-ELF audit

Codex CLI read-only rc=0, pinned S31 SDK
`08e0d30a74ad0bfd5a34933142b80f45619ee410`, reference ELF SHA256
`a09c1b7c86e7ff604ccf961563ce53e05f907086aaa9732fe9c400a44a73eb96`.
Private audit SHA256
`e39ac07903bcc45a0504e7f3819dfd873fb7fd63298fec80813b6733a1d64adb`.
Cold path `register_chipv7_phy -> phy_bb_init` calls RX table bootstrap,
then RX saturation/DC/gain-table generation, then `phy_reg_init`,
`phy_bb_agc_reg_update`, `phy_reg_update_new`, `phy_enable_agc`, and
channel setup. Conditional wake path also reaches the initialization
pair. ELF provides call edges; exact conditional branch execution in
D78-A is not independently logged. Native D43 already qualified the
AGC gate/pulse, not functional AGC or calibrated gain. Native D78
uses the D75 guarded late RX sequence.

## D81-B — physical source only

RDC Linvora-dev compiled the bounded reader derived from D79 with
`-march=rv32imac -mabi=ilp32 -static -Os -Wall -Wextra -Werror -s`.
Five parser groups pass (valid, malformed, missing/duplicate,
overlap, target bounds). Exactly two S31 ELF/linker-map dispatch
entries, paired word reads, chip ID 0x20 ECO0, direct JAL x0 only.
No third entry capture because D43 already has qualified enable
sequence evidence. At most 512 bytes per target, O_RDONLY /dev/mem,
PROT_READ, ROM range only, child timeout. No execution of ROM
routines, peripheral access, RF trial, flash access or reboot.
Only temporary RAM reader transfer; existing UART harness and
original runtime/fault screen, same boot ID before/after, cleanup.

| Entry | Decoded target | Prefix bytes | Routine |
|---|---|---:|---|
| 2f801628 | 2f823ef8 | 512 | phy_reg_init |
| 2f80157c | 2f82860e | 510 | phy_bb_agc_reg_update |

W510 `qualification-20261204/d81-phy-rom`; Linvora
`wifi-first-20261127/d81-phy-rom`. Exact target executable hash
`5b6e8dcfe8e50d36f9bb6293ca19bff4f43c89de8584c82bf237e3f51fe26ceb`;
gzip SHA256
`3ac59d0b1f24121e015b7a710ff11de6688de5bcaefb64a7c64318b3daf115c7`.
D81_ROM_SOURCE_PASS, UART_FREE, status 0;
independent D81_ROM_SOURCE_VALIDATED entries=2 paired_words=256.
7/7 private evidence files verified both hosts; archive SHA256
`22cfc043ac3096759730bbe9affa33be34fed0c5977f85078b35ccdcfe7dcb68`.
ROM body prefixes:
- reg_init `ab1e1f5e122dbd4a1ddb89ebbb52df7ccda8a48fc9af9bdea63d56d67c4c6b11`
- bb_agc_reg_update `b15c0172434cbd470a7fa286cdbb9f7514b1e7b8f667b22584c55aad869d80e1`

Only source reader and parser are public; vendor binaries/raw code and
captures remain private. No full flash digest was re-read in this
source-only probe; original image untouched; prior D78 physical digest
and restoration remain baseline.

## D81-C — comparison and decision

Directed Codex replay rc=0, private analysis SHA256
`a6a40ed4d1df136876093b5f3964d4e1bc0f6428dbe55c4257d47afac0aa6b97`.
The actual `phy_bb_agc_reg_update` is a 166-byte leaf
2f82860e..2f8286b4 (exclusive). Native D42 reproduces 14 of its 15
stores, including all 201080xx/201078a4/201070xx/201071xx operations.
The exact missing RMW is 20109c18 OR 00003800; this confirms its writer,
not the hardware function of each bit. D76 observed 10003802 before
promiscuous enable and during IDF RX. D75/D78 qualified only bit1.
No residual BB_CFG write and no repetitive read.

The 82-byte `phy_reg_init` wrapper 2f823ef8..2f823f4a (exclusive)
has 11 direct calls and a tail transfer to 2f827836. No direct MMIO.
It supplies bytes +289/+288 from the pointer at 2f07fc40 to
2f8278d8; that callee remains unavailable in prior source captures.
Earlier D74 source resolves 2f827db0 to 20107064/20107114 writes
of 00081825 (already native). Other direct callees incompletely
resolved; their observed differences are not established RX dependencies.
Do not treat adjacent ROM functions after return/tail as part of the body.

Pinned ELF later `phy_reg_update_new` sets 2010705c[26],
20107104[8:0]=1c0, and 201078c8[13:0]=0b97 (two masked RMWs).
The AGC leaf writes 20107104[8:0]=1c8 and the wake path calls it
after the update. Native preserves 2010705c[26], writes the AGC
leaf word at 20107104 and lacks a resource claim for 201078c8.
Late writer provenance, RX meaning, read effects and ownership
not established. Existing bootstrap readback is not a late access
contract. **NO-GO new MMIO and configuration writes.**

## Next discriminating gap: runtime gain lifecycle

The native bootstrap uses 79 uniform entries and 78/79 fixed
indices/counts, with 237 qualified data-port readbacks and 79
issued strobes, not gain RAM contents or calibrated gain.
In the pinned receiving ELF, `phy_rx_table_init` initializes
phy_param bytes +288/+289 to 79/79. `phy_bb_init` then calls
`phy_set_rx_gain_table` at 400111b8 (target 40012f34).
The latter tests RAM phy_param+0xa4[9] before the generation path
(D82-B correction; separate FE 20100434 load supplies restoration bits). Two calls
to `phy_gen_rx_gain_table` (40013098/d2) cap the returned indices at
79, store +289/+288, pass index+1 to `phy_wr_rx_gain_mem_new`
(400130be/f8), and set the RAM flag at phy_param+0xa4 bit9 after
the programming calls (40013102). It also derives 2010702c[14:8]
and 2010713c[24:18] (cap 76) from +289 before completion.
This demonstrates a reference software path absent from native
bootstrap. It does not show the actual live values/branch or prove
gain-memory contents, effective AGC, or causal reception.

D82 should first establish whether the named RAM flag and bounded
indices can be read passively under receiving reference lifecycle,
and/or recover the exact single 2f8278d8 callee using existing
archives first. No copy of proprietary gain table, calibration or
speculative RF/AGC/PBUS/tracking. No new native trial without a
source-backed discriminant and access contract. Kernel remains
49a9d9cbd178; no upstream PR. No native beacon.

Source: [bounded reader](d81/rom-phy-source-read.c) and
[strict parser](d81/validate-rom.py), [parser tests](d81/test-validate-rom.py).
