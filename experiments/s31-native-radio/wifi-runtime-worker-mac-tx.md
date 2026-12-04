# D54 S31 clock-off TX control baseline

Apply `wifi-runtime-worker-mac-tx.dtso` on top of the complete
[D53 profile](wifi-runtime-worker-mac-policy.md). D54 requires D53 and starts
only after D53 reports success. The W510 D53 baseline (kernel `78c130f5ff7f`,
BSP `5e37ea8d`) read `0001e7c0` twice at each of `201040d8`, `201040dc`,
`201040e0`, and `201040e4`, and zero twice at `20104c40`.

## Read whitelist

The audited S31 RV32 paths agree in both cached
`esp32-wifi-lib/esp32s31/libpp.a` revisions documented in the
[D50 audit](wifi-runtime-worker-rx-capture.md). Sections and call relocations
were inspected with RISC-V objdump 14.1.1.

| Address | Evidence |
| --- | --- |
| `0x20104d70`, `0x20104d60`, `0x20104d50`, `0x20104d40`, `0x20104d30` | `ic_stop_hw_txq` calls `lmac_stop_hw_txq`, which loops over q=0–4 and passes each active index to `lmacStopTransmit`. That function gets validity and clears it for the same q, then calls the disable helper if previously valid. The independent `hal_mac_deinit_twt_tx` path uses the enabled getter for q=0–3 when the PM wake check is false, and calls `lmacDisableTransmit` if enabled. Both getters read `0x20104d70 - 16*q`. The validity getter extracts bit 30 and the enabled getter extracts bit 31. `hal_mac_set_txq_invalid` clears bit 30 by read-modify-write. `hal_mac_txq_disable` clears bits 31:30 by read-modify-write. |
| `0x20104c00` | `hal_disable_mac` sets mask `0xf0` by read-modify-write. `hal_enable_mac` clears that mask by read-modify-write. The disable helper also saves and clears `0x20104c40` and writes zero to `0x20104c44` and `0x20104c30`. The enable helper restores its argument at `0x20104c40`. The archive relocation audit found no caller of those two helpers within either `libpp.a`. |
| `0x20104cac` | `hal_mac_deinit` reads bits 13 and 14 into TX/RX activity bookkeeping, polls bits 13–15 together conditionally before setting `0x00ff1000` by read-modify-write, and polls them again afterward. `hal_mac_init` reads the word and clears bit 12 and selected bits within `0x00ff0000`, using the mask returned by `pm_get_tx_blocks_retention_mask`. These paths establish retention and TWT-related usage. D54 records the raw word. |

The five TX indices form a **partial inventory**. The fixed helper address
formula has no bound. `pp_attach` calls `ppInitTxq`, which initializes 16
software entries at stride 52 from offsets 32 through 812 in `pTxRx`.
That loop has no TX MMIO. The PM retention selector returns either
`0xffffffff` or `0xfff1ffff` from software state, without enumerating
hardware queues. No authoritative total was established.

The sniffer enable path is called by `wdev_set_promis`. Its conditional
control-packet path passes selector 1 and enable 1 to
`hal_sniffer_rx_set_promis`. Selector 1 applies a mask at `0x201040fc`,
`0x20104100` and `0x20104108`, while selector 0 changes bit 2 at the D53
`0x20104c40` word. `hal_init` calls `hal_mac_rx_set_policy` with q=0–3 and
three zero policy arguments, alongside its own direct policy-word updates
for all four indices. The called helper rejects q>2 before its first MMIO.
`ic_set_rx_policy` forwards arguments to that helper.
`ic_set_rx_policy_ubssid_check` separately accepts q=0–3 and calls
`hal_mac_set_rxq_policy`. `hal_init` also calls
`hal_mac_rate_autoack_init`, whose body returns immediately in both archives.
These call paths establish RX configuration usage. Independent hardware TX
and automatic-response inhibition remain unproven.

## Guard, timing and records

D54 adds one 1000 ms phase to the 34150 ms D53 dwell, for 35150 ms total.
D52 and D53 reserve the additional time upstream. D54 uses its own deadline
and preserves the caller's tail reserve. Each four-byte word is exclusively
claimed and mapped for two reads, then unmapped and released. Before each
load the worker verifies an exact disabled RX CTRL pair (`0005b000`) and
rechecks the D52 guard. The guard requires `CLK_CONF1=003be5ff` with MAC
APB on and MAC core clock off, the existing owner, lease, power and reset
checks, and the restored FE TX-off state. A final CTRL and guard check
follows the last pair. The RMW and getter evidence supports the chosen reads
and exposes no known destructive read operation. Silicon read-side effects
and values under the clock-off guard still require physical validation.

D54 performs zero MMIO stores. D52 has already verified the inverse and
cleared its DMA pin. D54 failure releases its claims and uses the existing
terminal quarantine and reset path.

`S31_MAC_TX_WORD` records generation, address, actual read count, both raw
slots, q and the two bit observations. The read count identifies unused
`ffffffff` slots. A q of `-1` denotes a non-queue word. Bit fields are `-1`
unless an equal, non-all-ones queue pair was obtained. A set or clear bit
records only what the getter would extract from that pair.
`S31_MAC_TX_RESET_REQUIRED` reports outcome, stage, stable pair count,
total and `inventory=partial`. Success establishes the guarded clock-off
baseline only. A complete queue inventory, global TX and automatic-response
inhibit, clock-on semantics and passive beacon reception remain open.

Run the exact worker C extraction from this directory.

```sh
python3 -B test-wifi-worker-bb-clear.py /path/to/linux-s31
```

## W510 silicon result (2026-12-04)

All optimized and independent ASan/UBSan extraction tests passed: D54 24
cases, D53 19, D52 25. Native RV32 xipImage built on Linvora-dev with -j2.
The scope of this experiment is a read-only clock-off baseline.

| Register | Two equal reads | Observed bits |
| --- | --- | --- |
| 20104d70 (q0) | 00000000 | valid=0 enabled=0 |
| 20104d60 (q1) | 00000000 | valid=0 enabled=0 |
| 20104d50 (q2) | 00000000 | valid=0 enabled=0 |
| 20104d40 (q3) | 00000000 | valid=0 enabled=0 |
| 20104d30 (q4) | 00000000 | valid=0 enabled=0 |
| 20104c00 | 00000000 | raw control |
| 20104cac | 0000e000 | raw retention/TWT-related value |

D53 policy unchanged (d8/dc/e0/e4 = 0001e7c0, c40 = 00000000).
D54 terminal report: generation=1 outcome=observed stage=stable
completed=7 total=7 inventory=partial. Owner returned 0 with all earlier
markers and S31_MAC_TX_PHYSICAL_PASS. Full flash candidate digest verified
before boot. Original flash was restored bit-for-bit by full 16 MiB digest,
original runtime passed, eth0 present, CPUs 0-1 online, UART free,
FINAL_STATUS=0. External USB storage was not present and was not tested.

Candidate full SHA256:
e2e8e9e729ff8ef062eeab21e1c45b94535ed7ce3a9286c8aacfa07e904de8c4

Original full SHA256:
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494

Evidence archive d54-evidence.tar.gz SHA256:
e21a2a4670ab1d0105038dfd1ee912d7aecac6890fabd518605f94792caea1ea

Linvora-dev research: wifi-first-20261127/runtime-worker-mac-tx-inhibit-54.
The result does not prove all TX queues are off, independent automatic
response suppression, clock-on behavior or RX beacon reception. Next
investigate hardware response control before a constrained MAC clock-on
phase (ESP32-S31 Datasheet, preliminary v0.6, section 4.3.2.2).

Kernel checkpoint: `8f915a3c1d6baf286206081a7e87e781c34c2995`.
