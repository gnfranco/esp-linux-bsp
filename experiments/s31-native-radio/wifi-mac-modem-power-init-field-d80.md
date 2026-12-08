# D80 — S31 MAC modem-power initialization field feasibility

2026-12-08 UTC. Kernel D78-B
49a9d9cbd17852ac7d29ef232bf55ef32a74cacf; BSP D79
90b4546b18dd92a01cace85ba5b6def96b413f60.
D79-C physically recovered bounded ECO0 code, no flash or peripheral
access. See [D79 report](wifi-rx-cca-lifecycle-d79.md).

Directed Codex CLI read-only audit rc=0, log SHA256
bab8d25849de4bfe69d1a13c4e06aa87e32a54a5f06d2b60953288af23089149.
Pinned reference ELF SHA256
a09c1b7c86e7ff604ccf961563ce53e05f907086aaa9732fe9c400a44a73eb96.

## New field identity and boundary

S31 reg_base.h: MODEM_PWR_BASE=2010d000; exact word
2010d83c=MODEM_PWR_BASE+83c, not MODEM_SYSCON nor LPCON.
No exact register/field symbol for [20:17] found in pinned headers.
S31 libpp.a(hal_pwr.o), pinned D78 ELF and recovered ROM confirm
five RMW32 writers:

| Bits | Confirmed function / operation |
| --- | --- |
| 31 | pwr_hal_set_mac_modem_tbtt_auto_period_enable / disable |
| 30:21 | pwr_hal_set_mac_modem_tbtt_auto_period_interval |
| 20:17 | ic_mac_init clears 001e0000 and sets 00080000, value 4 on both PM paths |
| 16 | Preserved by all five, unknown semantic |
| 15:0 | pwr_hal_set_mac_modem_state_wakeup_protect_early_time |

TBTT fields reached through pm_enable_beacon_monitor_timer and
pm_mac_enable_tsf_tbtt_modem_wakeup; pm_tbtt_process through pp_timer_tbtt.
Ordinary passive promiscuous start / retune paths conditionally reach
shared ic_mac_init. No evidence that [20:17] is beacon-updated, that
it is an RX/LO dependency, or that it is TX-specific. ic_mac_deinit
has no direct access, two callback bodies still unresolved.
Neither D68 17-word vector, D78 added route word, prior native
PHY snapshots nor documented alias covers 2010d83c. 20104cac is a
different word and offers no readback/reset evidence for this field.

## Decision: NO-GO physical read or write

WIFIPWR clock source/divider, gate/force, PMU map and write-only
RST_WIFIPWR exist, but exact CPU access path/effective bus clock,
power, isolation, reset state and Wi-Fi PM owner hold are not proved.
Existing RF/ANA guard does not establish this contract. The vendor
RMW load proves use during configuration, not standalone load side
effects (clear, latch, acknowledge/coherence). Reset value and
retention of exact word also unknown. Reading value 4 after re-init
would not discriminate retention from known rewrite.

No new MMIO access, image, flash or configuration change. No
speculative clock/RF/AGC/PBUS/tracking. CCA also remains NO-GO.
No beacon or RFPLL lock claimed. Before a new physical sampler,
identify an independent earlier PHY/BB observation with a complete
S31 ownership/clock/read-effects/update/persistence contract, or
a causal lifecycle target with source-backed access and reset
semantics. Additional targeted ROM recovery of
pm_is_twt_start, hal_mac_deinit_twt_tx and phy_reg_init can close
specific software call edges; it cannot alone prove the missing
hardware behavioral contract. Do not treat repeated source-only
reads or configuration snapshots as RX discriminants.
No upstream PR.
