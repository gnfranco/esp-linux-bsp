# D64 MAC TX and response register inventory

Apply `wifi-runtime-worker-mac-tx-isolation.dtso` after the D63 RX-enable
overlay. The default-off `esp,phy-mac-on-tx-isolation-trial` property requires
D63 and its prerequisite chain. D64 adds 1000 ms to the combined MAC phase
and raises worker dwell to 52150 ms. The D63 subphase then uses the earlier
of the combined MAC deadline and 3000 ms from D63 entry. Without D64, D63
retains its 2000 ms cap.

The baseline is the physically passed W510 D63 kernel
`63bc92029c8e1a5111e6cda0ced143fe38cb1676` and BSP
`99f8117a0cd5261b00ca5a04f296aa5957774fcd`. The D63 evidence directory
`runtime-worker-mac-rx-state-63` records `D63 PHYSICAL_PASS FINAL_STATUS=0`.
D64 requires its own physical qualification.

## Read whitelist

| Address in read order | Cached production evidence |
| --- | --- |
| `201040d8`, `201040dc`, `201040e0` | `hal_init` directly updates four-context RX policy for contexts 0 through 3. D53 already sampled these with the MAC clock off. D64 samples them with D63's joint guards held. |
| `20104104`, `20104114`, `20104118` | `mac_txrx_init` uses read-modify-write. |
| `20104c80` | `hal_he_init` clears bits 31 and 30 in both revisions. The surrounding section differs. |
| `20104c8c`, `20104c98` | `mac_txrx_init` uses read-modify-write. |
| `20104cbc` | Selector 2 of `hal_mac_get_txq_state` reads the low 11 bits before the low-four-bit return. This path has no write. |
| `20104e04` | `hal_init_tb_tx` clears bits 15 and 14. The evidence establishes those local operations only. |

The cached binary sections are identical between the audited revisions for
the following functions.

- `mac_txrx_init` SHA-256 `0cb42eafd014be146070462d8654bd67227a530c613d12a7f8298f50dd682c3f`
- `hal_init_tb_tx` SHA-256 `94ef377d7885f236c8505746691f03b5e6645fd415dbd8f745ad5c9e5e18a6a9`
- `hal_mac_get_txq_state` SHA-256 `84aaa04d8fe866d36160fad33dcd2263674a70e9295a7b80e3096a6874fdbab0`

Production `mac_txrx_init` also sets bits 0 and 1 at `20104ca0`. That
extends the D55 audit of set operations only. D55's zero sample supplies no
clear semantics. The D64 whitelist excludes already covered D54 queues
0 through 4, D55 response and q0 flags, D57 fourth-context words
`2010401c` and `20104078` (both zero) and `201040e4`, `201040fc`,
`20104100`, `20104108`, and D61's `20104cb4`.

## Checkpoints and logs

Before the first MAC clock edge, the worker exclusively claims and maps
each whitelist word. It releases those resources if setup fails before
any edge. Once an edge is attempted, claims and the fixed DMA list stay
pinned through reset.

At each D63 checkpoint, D64 samples after the existing CTRL and cursor
pairs and before the fixed CPU descriptor checks. The full joint and
format guards bracket the snapshot, retaining exact FE `00800a50` and the
qualified clock word with TX PA/PBUS clocks off. The worker checks liveness
on both sides of each read. Each pair must agree and differ from all ones.
Active and after pairs must equal the corresponding before values.

```text
S31_MAC_TX_ISOLATION_WORD stage=<before|active|after> addr=<hex8> pair=<hex8>/<hex8>
S31_MAC_TX_ISOLATION outcome=<observed|failed> stage=<d63|alloc|claim|map|before|active|after|complete> checkpoints=<0..3> pairs=<0..33> pinned=<0|1>
```

The summary follows the D63 summary once. A word record contains both
samples when the read and liveness checks finish. The pair counter counts
accepted pairs, and the checkpoint counter advances only after the
snapshot's closing guard. A later D63 fault reports D64 as failed at
`d63`, even if all three D64 snapshots completed. A D64 failure stops the
joint trial at once, with the existing terminal reset handling and no
speculative inverse.

D64 adds zero MMIO stores and no RF release. It observes words under a
specific held configuration and establishes no global TX, ACK, or trigger
inhibit and no actual frame reception.

## W510 silicon qualification — 2026-12-05

Kernel commit: fd4b7d65bdf8951e7c7f0522041fb6ca59fd1cae.
Build on Linvora-dev with the existing RV32 toolchain/configuration:
no warnings or errors, checkpatch strict 0 errors/warnings/checks,
MAC clock trial stack frame 1264 bytes (limit 1280).
The overlay differs from qualified D63 only by the D64 property.

The exact extracted model passed 13 D64 cases (including first/last
claim/map failures, all-ones and unstable reads, active/after drift,
grant/deadline loss and descriptor fault after complete inventory),
17 D63 and 32 D62/D62.1 cases. Both optimized and ASan/UBSan runs
passed all 55 groups (110 model PASS markers), exit 0. Source hashes
match the compiled and modeled inputs.

| Address | Before | Active | After |
| --- | --- | --- | --- |
| 201040d8 | 0001e7c0 | 0001e7c0 | 0001e7c0 |
| 201040dc | 0001e7c0 | 0001e7c0 | 0001e7c0 |
| 201040e0 | 0001e7c0 | 0001e7c0 | 0001e7c0 |
| 20104104 | 87800000 | 87800000 | 87800000 |
| 20104114 | 000000ff | 000000ff | 000000ff |
| 20104118 | 00e00000 | 00e00000 | 00e00000 |
| 20104c80 | f8010c80 | f8010c80 | f8010c80 |
| 20104c8c | a3c81d2c | a3c81d2c | a3c81d2c |
| 20104c98 | 00000010 | 00000010 | 00000010 |
| 20104cbc | 00000000 | 00000000 | 00000000 |
| 20104e04 | 00000000 | 00000000 | 00000000 |

Every entry is observed twice. D63 CTRL again transitioned
0005b000 -> 8005b000 -> 0005b000; its write-ahead timestamps
were 107.585194 and 107.798614 (~213 ms apart). All 33 D64 pairs
were equal to their baseline pairs.

```text
S31_MAC_RX_ENABLE outcome=observed stage=complete attempted=2 verified=2 checkpoints=3 disabled_verified=1 pinned=1
S31_MAC_TX_ISOLATION outcome=observed stage=complete checkpoints=3 pairs=33 pinned=1
S31_MAC_TX_ISOLATION_PHYSICAL_PASS
```

All prior physical pass markers were observed. Candidate full 16 MiB
digest matched before boot. Rollback full 16 MiB digest matched;
original Linux booted with CPUs 0-1 and eth0, UART free,
FINAL_STATUS=0. USB external storage not attached/tested.
W510 managed channel 7 (2442 MHz) remained unchanged; associated
link reported -32 dBm and beacon interval 100 TU, which is not an
ESP32-S31 RF measurement.

SHA256:
- xipImage: a090b089b8752c99c083da630b69a2e6ae8eebab6e6b4224a6cf3bd5b20168e2
- bench.dtb: 3c553854b69562d67e7cceff0a82375466712ec6614c4560cd564b6347766e3f
- candidate full: f5bc87c7a17ddd58827320f78cc076f2b55070bd8c3037f31c818136e55b7f69
- original full: 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
- W510 evidence tar.gz: 9771678bba3d0126a0fbd892430802f8ec36f8d5003fe55a8c9ca6334427f797

Private Linvora-dev: wifi-first-20261127/runtime-worker-mac-tx-isolation-64.
W510: qualification-20261204/d64.

No new MMIO stores, RF release, global ACK/TX inhibit, physical RF
silence, RF lock or received frame established. Next investigate a
bounded combined analog RX debug + MAC RX/DMA attempt, retaining both
force-off fields, TX clock and TX PA/PBUS masks, and D64 inventory.
