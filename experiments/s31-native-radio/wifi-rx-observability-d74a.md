# D74-A — S31 RX observability audit and physical mask-ROM source probe

2026-12-07. Native code remains D73 kernel
`c95c510c989b6018bc60100287aa27bb6bac1a99`. BSP input
`7da6744323c7a6ab46edd9c59a31b38922b1bb72`; pinned SDK
`08e0d30a74ad0bfd5a34933142b80f45619ee410`. Both GitHub branch
heads and local worktrees matched; tracked files clean. No D73 repeat.

## Decision and scope

D73 matched the receiving IDF route/gate/map, but no DMA descriptor
or buffer changes. D74-A asks whether RF/BB activity reaches the MAC.
Two targeted Codex read-only audits completed (both rc=0). Neither
qualified a safe additional passive-RX MMIO transaction or independent
BB detection indicator. The second explicitly examined the strongest
MAC candidate, rather than equating a getter name with safety. Hence
**NO-GO for D74-B and for flashing an instrumented IDF sampler**.
The qualified D70-A reference still provides actual beacon proof,
not Linux RX proof. No native beacon or RFPLL lock claimed.

## Exact S31 library evidence

Pinned S31 `libpp.a(hal_debug.o)` field ABI is corroborated by
`esp_test_hw_rx_statistics_t` in
`components/esp_wifi/include/esp_private/esp_wifi_he_types_private.h`
and `esp_test_get_hw_rx_statistics`. The latter performs MMIO loads
and stores into the caller's RAM, not MMIO stores. A separate clear
routine sets 20104c00 bit 16 and pulses 20104308 bit 0, then clears
bit 16; linked hal_deinit also sets 20104308 bit 0. No such action
was performed here.

| SDK statistic | S31 address | Mask | Boundary |
|---|---|---|---|
| rx_mpdu | 2010430c | 0000ffff | MAC RX MPDU statistic |
| rx_end_cnt | 2010438c | 0000ffff | MAC RX end statistic |
| rx_datasuc | 20104388 | 0000ffff | MAC RX data success statistic |
| brx_err_agc | 20104310 | 000003ff | BB-related error statistic exposed in MAC bank |
| brx_err | 20104314 | 000003ff | BB-related error statistic exposed in MAC bank |
| nrx_err | 20104318 | 000003ff | BB-related error statistic exposed in MAC bank |

Both `esp_test_get_hw_rx_statistics` and `dbg_read_rx_count` read
2010430c twice, first for CFO high 16, then for MPDU low 16, and
read 20104360 twice for separate abort statistics. This is strong
evidence against a simple low16 read-to-clear on every load. The
pinned SDK iTWT example `examples/wifi/itwt/main/wifi_stats_cmd.c`
reads the hardware statistics and has a separate clear command.
Nevertheless these getters were discarded from the actual receiving
reference link; they do not prove ordinary promiscuous-RX whole-word
read side effects, latch/snapshot consumption, enable/reset ownership,
or wrap/saturation rules. The names alone do not place the increment
relative to BB, filtering, and DMA. No unqualified read was issued.

Candidate reference drafts (five counters and separately narrowed
MPDU-only pair) remain private and unapplied under d74-a-ref and
d74-mpdu. The Codex five-counter draft passed 15 synthetic parser
cases; the narrowed parser is syntax-checked only. Neither candidate
was built as firmware, flashed, or qualified; do not use them until
the access contract is established.

## New physical evidence: S31 mask ROM, no RF/PHY calls

As an independent source-recovery step, a small RV32IMAC ilp32
static probe was compiled on Linvora-dev with the already installed
14.1.1 toolchain, `-static -Os -Wall -Wextra -Werror -s`.
It runs only on the already-qualified original Linux image in a
child with a 10 s alarm, opens /dev/mem O_RDONLY, maps fixed 4 KiB
ROM pages PROT_READ, and reads only seven named dispatch entries
and 33 aligned words per explicitly decoded JAL x0 target.
The official S31 soc.h bounds the mask ROM at [2f800000,2f850000).
Unknown entry encodings, target bounds, unstable reads or ECO mismatch
refuse. No ROM routine invocation, no peripheral or SRAM data reads,
no RF calibration, no deliberate TX or MMIO stores. No flash write.
The pre/post original runtime profile checked CramFS RO, both harts,
eth0, kernel 6.18 and same boot ID; screened dmesg and UART-free
checks passed. Temporary RAM upload cleaned. No monitor was required
because this was a ROM code-source probe, not an RF experiment.
No new full flash digest measurement or USB storage qualification
is claimed; original flash was untouched.

7/7 direct dispatch entries and 231/231 paired code words stable,
S31 chip=20 (hex), ECO0, return 0:
`D74_ROM_READ_COMPLETE`, `D74_ROM_SOURCE_PASS`, `UART_FREE`.
The physical source result is **not Wi-Fi RX PASS**.

| Pinned ROM symbol | Entry | Physical target | Decoded access (not execution) |
|---|---|---|---|
| phy_get_cca | 2f8015b8 | 2f8256c0 | 2010701c bits 7:0 sign-extended; exact metric/threshold not established |
| phy_get_cca_cnt | 2f8015bc | 2f8256fa | 20107c5c[26:0], 20107c60[26:0] copied to caller; 20107c5c[27] returned from a second load |
| phy_set_cca_cnt | 2f801658 | 2f8256cc | modifies 20107c58 low 27; optional sets bits 27/28; NOT called or proposed for passive sampler |
| phy_get_noise_floor | 2f8015c8 | 2f82571e | 20107050 word OR fffffc00, previously qualified raw path |
| phy_get_rssi | 2f8015d4 | 2f82572a | noise word as above, plus 2010706c[15:8], existing formula |
| phy_read_hw_noisefloor | 2f801414 | 2f827d72 | 2010708c[11:0], subtract 4096 and arithmetic shift by 2 |
| phy_get_rx_sig_pwr | 2f8015d8 | 2f829ea2 | nonleaf calls before reads, calibration caller in libphy; no safe read-only whole-function claim |

The CCA counter pair in the BB bank is a new concrete source lead,
not a documented free-running packet detector. Explicit setup exists,
and no ordinary passive-RX use or counter state/clock/latch/retention
contract has been established from these bodies. Do not copy the CCA
setup, call the measurement routines, or treat a CCA count as a
preamble/frame. The noise/RSSI paths indicate telemetry, not verified
packet events. Direct code reads are not behavioral MMIO measurements.

## Provenance

- SDK S31 libpp.a SHA256 `49114148cd7690370b8e2e5734cacf15ed20091aa390c6e8c4b8ae15d1c198e8`
- SDK esp_wifi_he_types_private.h `928b50eef6e9daa369a1c0f2aca8f07dde79b952eda2cdeb5355541fe1b2469b`
- SDK esp_wifi_he_private.h `e7e1c916e6d7fee2f4d704f7591cac53250ce61a50b2366566dcc10d64b6e722`
- S31 rom.phy.ld `748c4e0f5025669eee634d65db18d9d82837d1c7fa48c35381aead1cc9a99edf`
- S31 soc.h `e1de6f858e84d0655b7f80fec18b89b333493ce89bd152755eaf618432e07c9d`
- D70 reference ELF `7e36803739c11d44d59ab1ee65a2e04dd18fb31117791b08ec84c6b8041ac6f1`
- D74 general audit `41fce892a0c26b57813740789020b0ff42d75847146097c8b9ad49594d195309`
- Focused counter audit `32d8a36180fa07438725027e72f346fe371738a5e35ae740264d19e3c0cf026b`
- New source probe [read.c](d74/rom-source-read.c) `ed58f5028532b0e3b74fe0dfb49a126e15769d6510cb3cbbd41b9fc59393b3f5`
- Probe ELF `7441e66a7833a5b88ad0748e1d2e3472aa5b03da44972b6c3a14a49a3b430047`
- Probe gzip `ba9589253d06f799b1e9e4ec914b8a51a654b2c4c1dc2229a416c53b6783bee9`
- Physical private evidence archive `14aa70fe2ff79335995cf63c82c5f6923fe6e88210323ccebc6047b961fc0c26`
  7/7 manifest entries verified independently on W510 and Linvora.
  W510 qualification-20261204/d74-rom-source; Linvora research
  d74-rom-source/evidence, private decoded spans and ROM-BODIES-SHA256SUMS.
  No raw vendor binaries, raw disassembly, UART, or network details published.
- A third focused Codex review of the recovered ROM evidence timed out
  at 120 s (rc=124, no final report). Its private stderr SHA256 is
  `c84fc670799320225423fcf1979cc2d0a0a3a0e1b06126ee33f66f1e8bb5cacc`.
  The table above is an independent decode of the verified samples,
  not a fabricated Codex GO or a functional qualification.

## Next discriminating gate

Obtain S31-specific whole-word RO/register-access contract for
2010430c (MPDU/CFO) or 2010438c (RX end) and the precise hardware
increment path, or qualify autonomous existing 20107c5c/60 without
setup writes. Investigate actual S31 RX/CCA lifecycle, enable/reset
state and owner through source/call graph; a separate source contract
is a prerequisite, not a reason to perform speculative reads. If
qualified, instrument the proven passive IDF reference with one
bounded field, guard clocks/power/reset/owner and deadline, compare
against validated beacons. Only then add Linux read-only observation
over D73; no new MMIO configuration writes, no upstream PR. A MAC
event with empty DMA can narrow the downstream failure; a flat
unqualified or transient field does not prove no PHY detection.
