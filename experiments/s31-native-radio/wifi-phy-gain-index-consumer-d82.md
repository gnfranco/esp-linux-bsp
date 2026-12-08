# D82-A — PHY RX gain index consumer source (2026-12-08 UTC)

Baseline D81 BSP b4a893f1050fb84fbcff517b7c5b9d1854325442, native
kernel 49a9d9cbd17852ac7d29ef232bf55ef32a74cacf. D81 proved the
`phy_reg_init` wrapper loads two live PHY RAM bytes and calls
2f8278d8. No archived body found. Recover this one exact callee
without running it; no peripheral or flash access.

Linvora compiled the exact reader with RV32IMAC/ILP32 static,
-Os -Wall -Wextra -Werror. Seven parser test groups PASS.
Chip ECO0 ID 20 / 0. Paired caller 2f823f10 word 1c9030ef is
D81-proven direct JAL ra; independently decode and require
target 2f8278d8. Paired read 128 aligned words, 512 bytes max,
O_RDONLY /dev/mem + PROT_READ only in approved ROM range,
child timeout 10s. No ROM call, no MMIO/peripheral read or write.
Original Linux boot ID and runtime/fault screen matched before/
after; temporary RAM reader removed; UART_FREE, status0.
D82_ROM_SOURCE_PASS; independent D82_ROM_SOURCE_VALIDATED
caller=2f823f10 target=2f8278d8 paired_words=128.
W510 `qualification-20261204/d82-gain-source`; Linvora
`wifi-first-20261127/d82-gain-source`.
Executable SHA256 `cae8b47ddf48f3ed952e88eb19818f5034f0c5b3c51e2d667a1eaae1d0f18da6`;
gzip `084c17afe15100a1d5b5b0edb66f39e6a907dd4dfe12e8952397a3759ff50a7c`.
7/7 private evidence files checked both hosts; archive
`a75012e497d31bc530603b6aec0be02d08db610527ea6f35d75c5e01adf09b2d`.
512-byte prefix SHA256
`0bc21cc05098bbfd695864d4a7819454f0a6e12cf93bfe8606021e465a277840`.
No full flash digest re-read for this source-only run; full original
flash untouched and prior D78 restoration baseline unchanged.

## Exact parameter dependency

Reachable leaf 2f8278d8..2f8279b0 (exclusive), 216 bytes,
return at 2f8279ae. No call or indirect tail. Arguments from
D81 wrapper: a0=phy_param_rom[289], a1=[288].
All stores below are exact source-derived RMWs; no new native
configuration write or live access qualified here.

| Address | Field/mask | Value derived by leaf |
|---|---|---|
| 2010713c | [24:18] 01fc0000 | (a0-1) masked to 7 bits |
| 20107094 | [8:2] 000001fc | (a0-1) masked to 7 bits |
| 2010702c | [14:8] 00007f00 | a0 masked to 7 bits |
| 2010705c | [18:0] 0007ffff | 3000 fixed |
| 201008bc | [11:4] 00000ff0 | a0 (8-bit zero-extended argument) |
| 201008bc | [19:12] 000ff000 | (a1+80) masked to 8 bits |
| 2010702c | [31:24] ff000000 | 0x32 |
| 2010702c | bit23 00800000 | set then clear (separate RMWs) |
| 20107128 | [31:24] ff000000 | 0xd2 |

D42 native bootstrap uses 79/79 values, yielding 78,78,79,
3000,79,159,0x32,0xd2, and defers the pulse until guarded RX
arm. Thus exact parameter consumer is now source-proven.
2010705c bit26, 20107104, 201078c8 are not written by this leaf.
This is digital configuration provenance; it neither proves its
causal effect on packet detection nor gain RAM contents, RF lock
or effective AGC. No code bytes or raw disassembly published.

## D82-B feasibility audit and D81 correction

Read-only Codex audit rc=0, pinned receiving ELF. Private audit
SHA256
`14a0a558eeb54a88157efaf84271526e83c9cbef9a4c714854fc541707f653d0`.
Correction to D81 report: branch 4001301e tests **RAM**
phy_param+0xa4 bit9, not FE 20100434[9]. The FE load exists in a
separate register for restoration around optional DC calibrations.
The active symbol phy_param is a 508-byte writable DRAM object
at 2f010c98. Byte2 default bf; indices +0x120/121 start 0/0
and bootstrap writes 79/79. Flag bit9 default clear, set after
the two gain-memory programming calls return. Registration and
tracking can clear it; recovery/retention complicates provenance.
The generator may yield either index 79 after cap.
GO **reference-only** paired volatile RAM samples pre-enable and
between actual accepted first/second beacon, exact 400ms window.
Reject mismatches, out-of-range indices, timing or beacon bracket
failure. Report masked completion bit and bounded indices only
(byte2 default match as context), no raw proprietary table.
No additional MMIO, PHY/tracking calls or Linux configuration;
a retained set marker is not fresh calibration, actual gain
memory content, causal RX or proof of effective AGC. No
native beacon, no upstream PR. D82 reference implementation pending.

[Reader](d82/rom-gain-source-read.c) /
[parser](d82/validate-rom.py) / [tests](d82/test-validate-rom.py).
