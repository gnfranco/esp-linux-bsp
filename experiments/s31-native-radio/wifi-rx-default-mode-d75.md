# D75-A — S31 default Wi-Fi RX mode: source evidence (2026-12-07 UTC)

Baseline: Linux `3d87531ecb637ccb383c7c7fe49a6de1e84684f3`,
BSP `1d19aa4826241dede32c18a8a97b9de7112ba58d`,
ESP-IDF `08e0d30a74ad0bfd5a34933142b80f45619ee410`.
[D74-B](wifi-runtime-worker-mpdu-observe-d74.md) completed with a
valid flat zero MPDU pair, unchanged DMA, no native frame and
LOCK_UNKNOWN. Do not equate the diagnostic PASS with functional RX.

## Source and physical ROM audit

Codex CLI verified the receiving D74-A ELF and its S31
`esp_phy_enable_wrapper()` sequence in
`components/esp_wifi/esp32s31/esp_adapter.c`: after
`esp_phy_enable(PHY_MODEM_WIFI)`, it calls
`phy_wifi_enable_set(1)`, then the BB watchdog setup. The disable
wrapper requests 0 before PHY disable. S31
`components/esp_phy/include/esp_phy_init.h` describes this API as
default Wi-Fi receiving mode enable/close. No native matching request
was established. COEX independent LP selector (2010f008) remains
unmeasured but no reached programming or causal RX dependency was
identified: NO-GO for another COEX trial.

A new **RAM-only, O_RDONLY mask-ROM code** probe reused the qualified
D74 source-read procedure on the original Linux. It requires S31
chip ID 0x20, ECO0, direct JAL x0 dispatch, ROM-only range checks,
33 consecutive code words each double-read and compared, a 10 s
child alarm, exact target payload digest, UART exclusive use and
original runtime/fault screening before/after. No peripheral MMIO
read, ROM invocation, flash write or reboot was performed.

- Entry named by S31 ROM linker script: **0x2f80145c**.
- Actual target: **0x2f828220**.
- Function implements aligned 32-bit RMW of **0x20109c18, bit 1**:
  nonzero argument sets mask 0x00000002, zero clears that mask;
  all other bits preserved. No other MMIO access or calls in this
  function. This is a source-level register contract, not an
  assertion of RF lock or a packet-detect event.
- SDK S31 `modem_syscon_reg.h` identifies address as
  `MODEM_SYSCON_WIFI_BB_CFG_REG`, R/W whole word, reset zero;
  individual bit meanings are not in that header.
- **Native conflict:** D74's `s31_worker_mac_on_rx_live()` path
  (see actual driver guard around the
  `s31_worker_rx_word_matches(p->sys + 0x18, 0)` call) explicitly requires the entire word
  zero, as do several pre-RX guards. The earlier RX bootstrap
  deferred the unrelated vendor OR of 0x3800 because of this zero
  policy. Do NOT infer or program those other bits. The completed
  D74 joint worker is evidence of the qualified zero guard, not a
  direct live reference RX-mode capture.

## Physical result and provenance

D75_ROM_SOURCE_PASS; code probe exit 0, target SHA256 PASS,
same original boot ID, original cramfs RO, both harts, eth0 present,
fault screen before/after, UART_FREE. The unchanged flash was not
rewritten or rehashed in this RAM-only experiment. Probe
binary SHA256
`928ae9c79089ff70ac493e7bc732ba7396e2656a06f5182da7c7011edad8c265`.
Private evidence archive SHA256
`d4fd0d67a9b4da354aa79b4a6e9171bc5119f500b255966f6b17bbb35b5803e9`;
6/6 manifest items verified on W510 and Linvora. Private archives in
W510 qualification-20261204/d75-rom-rxmode and Linvora
wifi-first-20261127/d75-lifecycle. No raw ROM bytes or disassembly
published.

## Next gate

One paired, guarded read of WIFI_BB_CFG in the receiving passive
IDF window, after first validated channel-7 beacon and before a
later validated beacon; compare bit 1 with the native zero policy.
No new RF configuration or stats getter, no association/active scan
or deliberate TX. If bit 1 is SET, audit phase-aware native guards,
exact prestate zero, single bit set/verify, strict TX isolation and
reverse restore before D73 gate/route/FE inverses. If CLEAR or
inconclusive, no native change on this evidence alone. IDF RX mode
source is not yet a demonstrated native hardware causal fix.

This checkpoint is a physical ROM-source PASS, not reference
correlation or native reception. No kernel changes or upstream PR.
