# D53 S31 MAC policy observation

Apply `wifi-runtime-worker-mac-policy.dtso` on top of the complete
[D52 profile](wifi-runtime-worker-mac-rx-prep.md) to opt in. D53 passed its host model and guarded physical read-only
observation on W510 on 2026-12-04. D52 kernel `235f92c0510b` and BSP `1d1733d` qualified the
W510 path through its base and window inverse. See the cached
`runtime-worker-mac-rx-base-52/w510-evidence/terminal-dmesg.log` for the
`2f034000` DMA handle, `00034000` forward pair, fresh `2f000000` C70
pair, restored `00800000` base pair and disabled `0005b000` control pair.

## Read whitelist

The archive identities are recorded in the
[D50 audit](wifi-runtime-worker-rx-capture.md). D53 independently decoded
targeted S31 RV32 functions in both cached `s31-radio` and
`s31-radio-v6.1.1` copies of `esp32-wifi-lib/esp32s31/libpp.a`. The
access patterns below agree in both.

| Exact addresses | Evidence in both archives |
| --- | --- |
| `0x201040d8`, `0x201040dc`, `0x201040e0` | `hal_mac_rx_set_policy` rejects unsigned q > 2 before access, then computes `(0x08041036 + q) << 2` and repeatedly loads and modifies that word. `hal_mac_set_rxq_policy` corroborates the address formula and successive read-modify-write updates of bits 8 and 1. |
| `0x201040e4` | `hal_sniffer_enable` repeatedly loads and modifies this fixed word, setting bit 17 and masking low fields. |
| `0x20104c40` | Selector 0 of `hal_sniffer_rx_set_promis` loads this fixed word and preserves the other bits while changing bit 2. |

These uses are consistent with configuration words. The cached evidence
reviewed for the five words shows no known destructive or read-clear
operation. The HAL accesses do not establish silicon read-side-effect
semantics or expected values with the core clock off. The selector 1
words `0x201040fc`, `0x20104100`, `0x20104108`, and the subsidiary
indexed words `0x20104004 + 8*q` and `0x20104060 + 8*q` are outside
this minimal sample. The TX disable helper corroborates the address
formula `0x20104d70 - 16*q`. Its body does not bound valid q or establish
the complete TX queue inventory, so D53 omits all TX registers.

The cached SDK modem clock definitions and D52 ROM RX-disable audit
supply the guard and disabled-control contract. The SDK ROM PP linker
map does not supply these policy helper bodies. The evidence for policy
addresses is the archive code summarized above.

## Snapshot procedure and markers

D53 starts after the successful D52 inverse and final checks.
It claims and maps one exact four-byte word at a time, keeping the D52
control mapping for pre-read and final validation. Each load follows a
pair of guarded control reads requiring `0005b000` and a fresh D52
guard check. That guard requires `CLK_CONF1=003be5ff` with MAC APB on
and the MAC core clock off, the existing owner/lease/power/reset checks,
and the restored FE state with TX clocks off. D53 adds zero MMIO stores
and exposes no additional DMA address. Each policy word is unmapped and
released immediately after sampling or failing. The restored D52 base
allows the DMA allocation to be freed even if D53 fails.

The profile adds 1000 ms to the 33150 ms D52 dwell. Upstream phases
reserve both budgets, D52 retains the 1000 ms tail, and the snapshot
has its own deadline and preserves the caller's tail reserve. These
are admission and per-load checks. They cannot bound a hardware bus
transaction that never completes.

The existing D52 markers describe the completed inverse.
`S31_MAC_POLICY_WORD` records generation, address, actual read count
and exact values in order. An unread slot is printed as `ffffffff`;
the read count distinguishes it from an actual all-ones value.
`S31_MAC_POLICY_RESET_REQUIRED` reports outcome, stage and stable
pair count. Success requires five equal pairs, each different from
all ones, and the final disabled-control and guard checks. Failure
returns through the existing terminal quarantine path.

Before a MAC bit 9 trial, establish an independent hardware TX and
automatic-response inhibit and verify its scope, including any
response path independent of TX queues. Determine the valid TX queue
inventory from authoritative evidence. Qualify a separate bounded
clock transition with exact old and new states, inverse and terminal
failure handling. Preserve the existing owner, power, reset and IRQ
checks, disabled RX and FE TX clock state. Repeatable D53 values would
establish only the clock-off policy baseline. Quiescence, auto-ACK
suppression and RF lock remain unproven.

Run the exact worker C extraction with
`python3 -B test-wifi-worker-bb-clear.py /path/to/linux-s31`.

## W510 physical result (2026-12-04)

The independent Linvora regression passed the full suite in optimized
and ASan/UBSan configurations, including 19 policy cases and all 25 D52
MAC inverse cases. The Codex CLI run itself reached its timeout; the
independent regression and incremental build both completed successfully.

- xipImage SHA256: 5c27c5708f42ac1d4108fec528da09e3230ca6987becfce744dd97a0521bf1ce
- DTB SHA256: 1e3a1aa0eaa0def10421974402c87fd4067f7437c25f242589e999bbc25d1824
- Full candidate SHA256: 28461670471cdbe803bdba16f4db73922634249a472934bcdb481357aa324c5a

Baseline and candidate whole-flash digest checks passed. D52 inverse,
TSENS raw-active, analog calibration, RX DMA preparation and all required
physical markers passed again. The five D53 pairs were:

| Address | Read 1 | Read 2 |
| --- | --- | --- |
| 201040d8 | 0001e7c0 | 0001e7c0 |
| 201040dc | 0001e7c0 | 0001e7c0 |
| 201040e0 | 0001e7c0 | 0001e7c0 |
| 201040e4 | 0001e7c0 | 0001e7c0 |
| 20104c40 | 00000000 | 00000000 |

S31_MAC_POLICY_RESET_REQUIRED generation=1 outcome=observed stage=stable completed=5 total=5

S31_MAC_POLICY_PHYSICAL_PASS, MASTER_TERMINAL_CAPTURE_RC=0,
RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE
and FINAL_STATUS=0. The restored runtime verified the USB controller
and root hub but did not exercise external USB block storage
(USB_EXTERNAL_STORAGE_NOT_TESTED). Linux 6.18, both CPUs, eth0,
CramFS root and DMA alignment/cache ops passed.

Cloud evidence: runtime-worker-mac-policy-53/w510-evidence.
Evidence archive SHA256: 681f27a6357b0ea9c55210e1f0b007482740e6a5d3f41f45b30581ecbcb4b8e6.
Terminal dmesg SHA256: 41cd8813fa595b1ae517664278bf7dc143716bea7f438975fc460bfe19c129eb.
Owner log SHA256: bbe55a0e2cafe9a6b973541bbed4d2a0ccf978c968b0e00ea17071fa91dd23b3.
Restored log SHA256: 98cb88c4eb186a19bd55e767ae6a54ffe4e7e2a07e5cf86b08c7ab752b47e1b0.

The observation is qualified only under the existing clock-off,
RX-disabled condition. Four equal words do not establish aliasing,
and neither the field semantics nor a no-auto-response state is
proven. No new policy stores, no RX arming, no TX, no beacon,
no proof of physical RFPLL lock. The next gated task is to establish
the TX queue inventory and independent automatic-response inhibit
before any distinct MAC core clock transition.
