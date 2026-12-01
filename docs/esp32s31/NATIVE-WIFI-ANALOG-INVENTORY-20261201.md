# Analog prerequisites after partial PWDET/FE

Linux base `c55458839c9e8f179179caaf91914c69bfb950a7`, BSP base
`363b1c22f73f8081ba8542dbefa81a79c23541ba`. Append
`wifi-runtime-worker-analog-inventory.dtso` to the physically qualified
[partial PWDET/FE stack](NATIVE-WIFI-PWDET-FE-PARTIAL-20261201.md).
The default-off profile runs the 13 established stores and samples the
next group at their verified endpoint.

Require `S31_ANALOG_INVENTORY_RESET_REQUIRED`,
`S31_PWDET_FE_PARTIAL_RESET_REQUIRED` (13 stores), and
`S31_MASTER_TERMINAL_RESET_REQUIRED` in the same generation. The inventory
takes two matching samples of FE+0x80c, LP_PERICLKRST+0x30, and LP
AON+0x68. The master guard verifies both analog latches, selector, route,
timing, power, PBUS, ADC, and TX/RX/frequency inhibits before and between
passes and following the second pass. These reads use the existing FE
aperture, LP peripheral clock/reset snapshot and LP AON syscon. The
vendor LP_PERICLKRST header identifies +0x30 bits 30 and 31 as TSENS
clock enable and reset enable. LP AON+0x68 bits 2:0 are SAR2 PWDET CCT.
The inventory shares the 400 ms partial-phase budget and its reserved
lease window. On drift, failed read, or expired deadline, the already
pinned terminal owner requires external reset. The same reset path
applies after success.

Record the full log, elapsed time, reset result, and restored flash
digest. This checkpoint samples controller registers and dependency
state. It issues zero additional stores or analog commands and leaves
the TSENS data aperture unmapped. Verify acquisition on Orion before
using the values as a native baseline.

## Routing and transaction requirements

The SDK ESP32-S31 `regi2c_impl.c` ignores logical host ID. For slave
index n in `i2c_ana_mst_reg.h`, CONF2 bit n+4 selects hardware master 0
when set and 1 when clear. The SDK selects the slave by clearing
CONF1 bit n+2 in a 24-bit all-ones value. Use the actual live selector
and route, with the controller idle and qualified clocks and ownership.
These are the public HAL decoding rules applied to the two route words.

| Slave | CONF1 select bit | CONF2 route bit | Vendor 0x0003fa04 master | Native 0x00000004 master |
|---|---:|---:|---:|---:|
| PERIF 0x69 | 11 | 13 | 0 | 1 |
| TXRF 0x6b | 3 | 5 | 1 | 1 |
| BB 0x67 | 2 | 4 | 1 | 1 |
| RFPLL 0x62 | 5 | 7 | 1 | 1 |
| SAR master 0x10 | 9 | 11 | 0 | 1 |
| SAR slave 0x11 | 10 | 12 | 0 | 1 |

The native column describes the route bits only. Inventory captures the
current selector separately. The kernel's whitelist admits the existing
powered BBPLL reg4 read at its qualified temporary CONF2=0x204 and
CONF1=0xff7d. It resolves the master from that route and verifies the
exact live image with the existing command guard. The command keeps its
10 ms completion-poll budget, phase deadline and echo check. Same-command
echo alone can be stale if a command is dropped with an identical latch.
Keep the existing BBPLL experiment scoped to its qualified use.

For a new slave tuple, require write/read side-effect documentation,
verified ownership and a native route/selector baseline. On Orion log
both pre-command latches, selector, route and command issue time; prove
fresh completion by a busy transition or a validated latch change
distinct from the old value. An unchanged echo without independent
freshness evidence is inconclusive. A future masked update should take
a fresh byte, preserve every bit outside the allowed mask, issue one
write, verify its echo, and issue a new read to verify the whole byte.
Each command has its own deadline inside the phase and lease limits.
A failed command terminates the trial with reset and no retry. There is
no eligible write tuple yet and no userspace analog command interface.

## Orion vendor capture for the grouped continuation

Use the pinned vendor continuation oracle with an in-memory trace,
deferred printing, fixed-size records and an overflow failure marker.
Capture entry, individual store or command boundaries, and return of each
stage in the same first-calibration invocation. Record stage ordinal,
caller, raw arguments and return, monotonic timestamp, and silicon/build
IDs. Capture both ANA latches (+0x00/+0x04), timing (+0x08/+0x0c and
+0x24/+0x28/+0x2c), burst (+0x10/+0x14), CONF0/1/2 (+0x18/+0x1c/+0x20),
PMU analog/LP and RF clock/power policy, LP/PAU inhibits and TX/RX/frequency
control at entry and return. For each REGI2C operation record logical
host, slave, register, mask, old byte, outgoing byte, selector before and
after, route and derived hardware master, busy/completion and final echo.
Use software tracepoints for observed commands and completion reads.
Extra diagnostic commands can perturb the selector and latches.

| Stage | Expected landmarks and additional capture |
|---|---|
| 8 `phy_tsens_read_init` | Snapshot `0x20818018` and `0x20710030` at entry, after TSENS bit 0, after LP bit 30, and after TSENS bits 23 and 9. Capture immediate and return values where the vendor access path proves safe. Trace both `phy_set_tsens_power(1)` and the underlying `phy_set_tsens_power_` entry/exit, including caller, arguments, all nested commands, any other clock/power changes, and per-command native applicability. Look for reported CTRL0=`012f0669`, CONF1=`00fff7ff`, CONF2=`0003fa04`. The current oracle reference only reports CTRL1=`005b0063` across this stage, so include CTRL0 explicitly. CTRL0 decodes as a write latch for PERIF reg 0x06, data 0x2f, and cannot establish the helper's mask or full sequence. |
| 9 `phy_tx_pwctrl_bg_init` | Capture FE+0x808/0x80c/0x818 and LP AON+0x68 before and after each store. Check FE808 clears bits 2, 1, 3 in vendor order, FE80c sets 12 and 13 and clears 9, FE818 becomes 0x16a, AON68[2:0] becomes 4, then FE808 sets bit 16. Capture TX/RX inhibit and all TX enable controls around the group. Establish what bit 16 enables before admitting the store natively. |
| 10 `phy_i2c_rc_cal_set` | Trace logical host 1 TXRF slave 0x6b, registers 0x11[5:4]=3, 0x0f[7:3]=1 and 0x13[5:2]=9, including source of arguments and whole old/written bytes. Compare CTRL1 `0126136b`, CONF1 `00fffff7` and route `0003fa04`. The final latch is a write echo for TXRF reg 0x13, data 0x26. Verify the actual resolved master for every command in both vendor and later native runs. Include any prerequisite analog rail and local RC calibration handoff. |
| 11 `phy_filter_dcap_set` | Capture the local RC calibration producer, result/status and exact PHY parameter reads used for the arguments. Trace TXRF/BB commands and both resolved masters, including the observed CTRL1 `01090f67`. Capture at least two fresh calibration runs and associate each result with temperature and reset context. |
| 12–13 | Capture charge-pump programming and calibration poll completion later, including a separate RFPLL lock criterion. |

## Deferred fields and ownership

- TSENS+0x18 bit 0 and undocumented bits 23 and 9. Obtain the ECO0 register
  contract, access/clock prerequisites and side effects. LP_PERICLKRST+0x30
  bit 30 is documented, but its shared clock/reset ownership and the
  scope of any Linux or LP firmware TSENS consumer still need proof.
- PERIF reg 0x06 and any other TSENS helper accesses. The vendor route
  selects master 0 and the native idle route selects master 1. Qualify
  the required path without copying the entire vendor route/selector.
- FE808 background bits, FE80c background bits, FE818 replacement and
  LP AON SAR2 CCT. Establish the full group preconditions with TX
  inhibited, plus field-level ownership of AON+0x68 across Linux, LP
  firmware and both harts before modifying the shared syscon.
- TXRF RC writes and the dynamic filter dcap inputs. Obtain a coherent
  prerequisite trace through stage 10 plus native scoped selector and
  powered slave evidence. Observed RC initial arguments are evidence for
  that invocation. Later calibration and filter values must come from
  measured results.
- FE+0x40c bits 13–15, FE+0x438 and FE+0x420 remain outside the
  qualified partial FE sequence. Preserve the observed differences and
  collect immediate and delayed readbacks in the vendor trace.

## Physical result — 2026-12-01

Orion s31-runtime-worker-analog-inventory-20261201, first native generation: S31_ANALOG_INVENTORY_RESET_REQUIRED generation=1 fe80c=0001c000 lpperi30=00000000 aon68=00000000 ctrl0=00630466 ctrl1=005b0063 cfg=0000ffed route=00000004. Both earlier terminal markers (13 partial-FE stores and 2 master stores) and the new inventory physical marker passed. No new slave commands or stores; exact paired native baseline, not full vendor FE equivalence. TSENS peripheral clock disabled, SAR2 CCT zero; do not assume TSENS data aperture accessible yet. Shared LP/AON ownership unresolved. Nine new model cases and all previous regressions passed optimized and ASan/UBSan (LSan disabled); corrected model-only tsens_clk naming collision after Codex timeout 124. Strict checkpatch and XIP build clean. Full original 16MiB digest, restored runtime (SMP/USB/Ethernet), UART free, FINAL_STATUS=0, completed before host reboot. Host reboot at 01:29:40 BRT; serial CP2102N and USB JTAG enumerated again, UART free at 01:39:29. Independent post-reboot verification is separate.

SHA256 XIP 5632b5b13ca9049900054066fcd0a37134d972daf98b69c7fe4ce67473d7d0ee; DTB 80975f4fef4c350f9390ff412f9dafde5e65383472ad6348dcfa8c8acfefcf59; full candidate 51e29e7c157f6b040fafb9958ab4cb8d3eec791f836fb75ecb9d62219334c9ad; session 476b0959c18f66f8eb2a5a14613e2b700db33d14d2a63c1a190da5d342f62c81; owner 3d43229f8e0255ae25f26c3c8473ed109775a7ea235c6388764fc18cdcba9ad6; UART 3513af96a893dadac6cfe88722723021aa5d7ca0970ef64b0dffc392b2fa77c2; restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c; runtime 5803774abd2333fed24e9d9ba9ecc86875e3e8e8db48c71a61cf1af403df3031.
