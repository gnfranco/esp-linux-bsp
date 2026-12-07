# D73 — isolated COEX ordinary gate on qualified WIFIPWR

## Hypothesis and source evidence

The qualified D72 passive RX window enabled ordinary WIFIPWR on the
verified RC_SLOW Wi-Fi selector route and observed no DMA changes.
D68-C and D70-A each validated a channel-7 beacon in passive IDF RX.
D70-A observed selector 1, ordinary LPCON gate 7 and map 66660000.
D72 observed selector 1, ordinary gate 5 and the same map during RX.
Thus the incremental setting tested in D73 is COEX (bit 1) only.
D69 already qualified bit 1 alone at gate 4 -> 6 -> 4, with no DMA
frame evidence, but not jointly with D71/D72.

Pinned ESP-IDF commit 08e0d30a74ad0bfd5a34933142b80f45619ee410:
S31 modem_lpcon_reg.h and modem_lpcon_ll.h define ordinary RW
MODEM_LPCON_CLK_COEX_EN at 0x2010f018, BIT(1); the LL enable and
readback act on clk_conf.clk_coex_en. S31 modem_clock_impl.c
modem_clock_coex_configure() uses that setter, and WIFI_CLOCK_DEPS
contains COEXIST. BLE, IEEE802154 and COEX also have reference-counted
owners in IDF, so native ownership must remain exclusive.
The distinct COEX selector/divider is at 0x2010f008; its reference
operational value was not sampled. Force, map, reset, root and
analog policy are not changed. No claim of actual COEX clock delivery,
effective RFPLL lock, or causal necessity follows from gate readback.
The before/after diagnostic still reports LOCK_UNKNOWN.

## Design

Default-off opt-in on D72, separate verified COEX lease, ordered
one-bit gate edges 4 -> 5 -> 7 -> 5 -> 4 while Wi-Fi selector is 1.
No D69 coexistence. Retain the 4-second local window and existing
worker/session lease; reserve an additional 250 ms per COEX edge
and refuse if insufficient time. Both gate inverses must be ordered
after verified disable; on uncertainty preserve pinning and fail stop.
No new RF, clock force, map, oscillator, source selector, reset or
analog stores. No intentional TX or association.

## Results

Physical gate diagnostic verified on one attempt; original host
automation returned 1 because of asynchronous MMC printk interleaving.
The archived original trace passes independent strict replay after a
host-only parser correction (no change to the tested kernel/image).
No native frame evidence.

| Measurement | Result |
|---|---|
| Admission local time left / session margin | 2898150 us / 34324 ms |
| FE released, route SET | 4080c850, selector 0 -> 1 at gate 4 |
| WIFIPWR SET / COEX SET | 4 -> 5 / 5 -> 7, selector 1, ctrl 0005b000 |
| COEX SET / inverse durations | 168.664 ms / 128.570 ms |
| RX snapshots LPCON gate | 4 / 7 / 7 |
| COEX inverse / WIFIPWR inverse / route inverse | 7 -> 5 / 5 -> 4 / 1 -> 0, after verified MAC disable |
| Paired evidence | 15/15 stable pairs, each two reads |
| Other common fields | force/map 4/66660000; root/probe/power 04000000/0/40000000 |
| D68 v1 reads | 51/51 valid, all 16 non-gate words unchanged |
| PRE periodic samples | 263/262/263/262/262 |
| POST_RX periodic samples | 263/263/262/263/262 |
| POST_WINDOW periodic samples | 263/262/262/263/263 |
| RC_SLOW | LIVE_OBSERVED_WITHIN_PRE, 15/15 valid samples |
| Requested hold / worker elapsed | 200000 us / 690716 us |
| POST_RX pair end to POST_WINDOW sample | 218734375 ns |
| Independent monitor on channel 7 | 1665 received, 0 drops |
| Native DMA | zero descriptor-control or buffer changes; no-frame-evidence |
| RFPLL | LOCK_UNKNOWN |
| Original flash/runtime/UART | RESTORE_FULL_16MIB_DIGEST_PASS / RESTORED_RUNTIME_PASS / UART_FREE |
| Unmodified bench result | MASTER_TERMINAL_CAPTURE_RC=1, FINAL_STATUS=1 |

Full PRE/POST_RX/POST_WINDOW 17-word vector (gate word 4/7/7 only):
`5dc00000/ffff0000/91580002/ffffffff/ffffffff/ffff0000/c0000000/10201002/64646400/001be7ff/0000000{4|7}/66660000/00780369/00200a61/2900e448/0000f7ff/00002004`.

The exact timestamped MMC driver warnings at 113.964603 and
114.352302 were interleaved with deferred D71 edge and D68 snapshot
records. One such warning already exists in D71 (86.546105); D72
did not show it. This is not a claim that MMC behavior is proven
unchanged: no MMC functional regression test was run here. The
original runtime boot check passed after restoring flash. Keep
the warning and failed automation result in the archive. No
hardware retry was necessary to obtain this discriminating result.

The initial D73 parser rejected the physical record because the
inherited parser compared physical line adjacency. The corrected
D73 validator excludes ONLY the exact timestamped MMC warning
from protocol ordering; it still validates all generation, phase,
chronology, attempted/verified flags, full word pairs, gating and
counts, and does not change legacy validators' defaults. Synthetic
tests demonstrate interleaving is accepted only for that literal
warning, with malformed/extra records rejected. All old parser
tests and the corrected five D73 tests passed; the model/build
inputs other than the two parser files and tested kernel diff
remain unchanged. The archive was not modified; all 27/27 files
verified first on W510 and then independently on Linvora.

Independent replay:
`D73_COEX_ON_WIFIPWR_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE`.
Evidence archive SHA-256:
`3fe5ffe4213334f1a5901b675451675bd7d25f581b05056772eee520c93db853`.
Locations: W510 qualification-20261204/d73-coex and Linvora
wifi-first-20261127/d73-coex; independent-d73.log contains replay.
Kernel: c95c510c989b6018bc60100287aa27bb6bac1a99.

## Decision and next experiment

The ordinary LPCON gate, Wi-Fi route and power-state map now match
the receiving reference during RX, yet no DMA frame is observed.
This rules out the isolated late COEX gate request on top of
the D72 configuration as sufficient, not COEX involvement earlier
in initialization or physical delivery. Do not copy IDF PMU/MPLL,
DAC or analog words or invent a lock bit. Before proposing the
next write, audit S31-specific evidence for BB/AGC packet-detect
and BB-to-MAC/DMA handoff observability in real IDF RX, including
the independent COEX selector at 0x2010f008 (not measured in the
receiving reference) and lifecycle differences. Prefer an
isolated read-only discriminator that separates no PHY detection
from MAC/DMA delivery failure. No redundant flash tests, no TX,
no upstream PR.

## Official source SHA-256s

- `8b70d89d270234d39bc6e0ae439a7e63a86cecceff10c9d4ebeccefb81e62752`  components/soc/esp32s31/include/modem/modem_lpcon_reg.h
- `af916837fb4c4ed8092fba78a844cc656299acfd63764a420c4c4fdac3472453`  components/soc/esp32s31/include/modem/modem_lpcon_struct.h
- `5e6ce588f2e029aa3b895b57b0cfdad25efeacfc3cea835cdc320bcd06d5608f`  components/hal/esp32s31/include/hal/modem_lpcon_ll.h
- `53c1f8c25b86cbb8eff5d06633615dde605763310fa97bcd3261e9bd84cce56e`  components/hal/esp32s31/modem_clock_hal.c
- `bb7c9c6eed3fc1fad9bd8d951c2800dab03b8b4d643343ece9943403c5f1caa8`  components/esp_hw_support/modem/port/esp32s31/modem_clock_impl.c
- `f6cd061416a1356a7ca3cadb84ad9d8c137971cd9c167a74507ecd57d80f7edd`  components/esp_hw_support/modem/modem_clock.c

## Software QA (complete)

- Codex read-only source audit completed successfully, scoped implementation
  expired at 300 seconds after producing the patch and focused tests.
  LeakSanitizer under the Codex sandbox was unavailable (ptrace); reran
  independently on Linvora with ASAN_OPTIONS=detect_leaks=0, preserving
  ASan and UBSan.
- D73 extracted fault model (optimized and sanitized), D68/D69/D70
  snapshot and route, D70-B2 SAR2/XTAL and TIMG0, D71 and D72 models all
  passed. The full model preserved all 118 previous PASS markers and
  added two D73 profile markers (120 total). D73 strict parser synthetic
  tests passed; the qualified D72 trace still passes D72 and is rejected
  by D73. Decoder and existing parsers all passed.
- git diff --check and strict checkpatch: zero errors/warnings/checks.
- 27 build/model input hashes reverified; reused RV32 XIP build on Linvora.
  Sorted DTB comparison shows only append of the D73 opt-in.
- Candidate was reconstructed on W510 from the previously qualified D72
  kernel via bsdiff with independent whole-image/span digest checks.

## Candidate hashes

- `f7a5694891353dc007cf7a789a18ba6193356ef298234ed551507332e479b4db`  xipImage
- `f66294c7ded5d24cbccdee78e126e1c063498f09951e13aff8f135dc5e1c3b47`  package.tar.gz
- `48976fba08c0bbbf824c6fafc45f01f89a1f70791cb03989b3d156d09871ae1f`  candidate-spl.bin
- `80df471c17743e102840315ed018031214a07c1bcde7ad95dfca20956bea18b0`  candidate-dtb.bin
- `887f8bc0abfb41b4367a886b98c98c65d4efc81a64c1ecb6b93d544f60f2de12`  candidate-kernel.bin
- `591a3df071ec1625a3509995736bf0cdb05e1001279b57afec4d70ab02c5c044`  candidate-full.bin
- `552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`  full-backup.bin
