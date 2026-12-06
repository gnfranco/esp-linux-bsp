# Native S31 Wi-Fi execution checkpoint — 2026-12-06

## Update: D69 completed on silicon — 2026-12-06

Kernel 5977fbce4d08c91f921161f0135dbe39b58f31ee:
guarded default-off COEX clock trial. D69 qualified physically:
COEX bit 1 alone at 0x2010f018, 0x4 -> 0x6 -> 0x4 with the inverse
after verified MAC RX disable; PRE/POST_RX/POST_WINDOW 0x4/0x6/0x6.
51/51 valid readings, PRE identical to D68, only COEX bit changed
in both active vectors, LOCK_UNKNOWN. 200000 us requested, 259282 us
elapsed. 2,992 external channel-7 beacons without capture drops.
**No native frame evidence** (zero descriptor control and buffer
changes); S31_COEX_CLOCK_PHYSICAL_PASS is clock/rollback, not RX success.
RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE and
FINAL_STATUS=0. All 24 private evidence manifest files reverified on
Linvora. Archive SHA-256 b2c6e668f171dc9e93eb4f6cb00b812a6ab1ed50dc235abc65b3ff643c3ba581.
See [D69 report](../../experiments/s31-native-radio/wifi-runtime-worker-mac-rx-coex-clock.md).
Artifacts: Linvora runtime-worker-coex-69, audit d69-audit, W510 d69.
Full 116 model PASS markers, optimized/sanitized D68/D69 extraction,
parser QA, strict checkpatch and RV32 XIP build passed.

**Next D70:** WIFIPWR clock bit 0 as a separate discriminant with COEX
off, not a simultaneous 0x7 replay. Exact pinned SDK Wi-Fi LP source
selection and divider are configured before WIFIPWR enable. First
establish whether 0x2010f00c (WIFI_LP_CLK_CONF, selector/divider) is
qualified under native and receiving IDF conditions; reuse measured
evidence where possible, otherwise collect this narrowly scoped
read-only differential before a gate trial. Only with a qualified
source route test 0x4 -> 0x5 -> 0x4. If the route differs, separate
the source route and gate hypotheses. Do not copy entire IDF words,
touch RFPLL/analog or add TX. D69 does not rule out earlier COEX
lifecycle effects or joint dependencies. No upstream PR.

The D68-C/D68 sections below are historical reference, not current
instructions to rerun those completed experiments.

## Update: D68-C completed on silicon — 2026-12-06

The D68-C reference now demonstrably receives on the same S31: one
validated beacon in a 200 ms channel-7 window, 51/51 valid read-only
words, LOCK_UNKNOWN, 1491 independent reference beacons with zero drops,
original 16 MiB flash digest/runtime restored and UART free, FINAL_STATUS=0.
This is **ESP-IDF reference reception, not a Linux native beacon**.

See [D68-C report and D69 design](../../experiments/s31-native-radio/wifi-idf-rx-reference-d68c.md)
and [source/validator](../../experiments/s31-native-radio/d68-c/README.md).
The pinned IDF 08e0d30a SDK and bare-metal compiler now exist at
Linvora-dev ~/d68-c-sdk; source and evidence under the research d68-c
directory. All three evidence manifests have 24 verified files each.
The historical D68 baseline and original D68-C plan below remain context,
not instructions to repeat D68-C.

**Historical D69 design (completed above).** The receiving IDF LPCON
CLK_CONF 0x7 vs Linux 0x4 is now an operational differential. Official
S31 WIFI_CLOCK_DEPS explicitly includes COEXIST, mapped to LPCON bit 1.
Investigate lifecycle placement and toggle bit 1 alone (0x4 -> 0x6 -> 0x4)
under D68 owner/lease/deadline guards with default-off profile, software
models, sanitizer/build QA and physical rollback. Preserve WIFIPWR bit 0
for a separate experiment, do not change digital PMU/MPLL or analog/PLL
state speculatively. The kernel branch is still D68 a590439d. No upstream
PR until native solution is consolidated.

Supersedes obsolete Orion bench instructions in the 2026-12-01 handoff.
Linvora-dev builds, W510 runs physical bench via RDC, Orion retired.
Do not open upstream PR until the native Wi-Fi solution is consolidated.
Keep incremental physically qualified changes in the experimental branches
and preserve raw evidence privately, with hashes and summaries in BSP.

## Current baseline

- Linux: gnfranco/linux, experiment/s31-native-wifi-irq-broker,
  D68 kernel a590439de8f98ef2b1bdb1f4ecec67290112f423
- BSP: gnfranco/esp-linux-bsp, experiment/s31-native-wifi-task-lifecycle,
  D68 physical doc at experiments/s31-native-radio/wifi-runtime-worker-mac-rx-phy-snapshot.md
- D66 FE release and D67 sniffer policy qualified; D68 adds 17-word
  read-only snapshots in three phases. All 51 reads valid/identical.
  D68 no native frame, despite 3006 external channel-7 (2442 MHz) beacons.
- No documented S31 RFPLL lock bit: CP DONE, frequency-cal DONE, controller
  BUSY and digital PLL power are not LO lock. Record LOCK_UNKNOWN.
- Original 16 MiB digest verified after rollback and original runtime
  restored; UART free. W510 physical logs under
  ~/source/esp32s31-bench/qualification-20261204/d68.
- Linvora research root ~/deps/s31-research/wifi-first-20261127,
  D68 artifacts runtime-worker-phy-snapshot-68; audit d68-audit.
  Evidence archive SHA256 08d85bd6ed6b82106fab1c8751488b2e066f9776f80c10c382f736e119cbe8aa,
  24 manifest files verified on Linvora.
- Kernel worktree ~/projects/linux-s31; BSP ~/worktrees/s31-wifi-task-lifecycle;
  build O=wifi-reserve-kbuild-01 under research root, use RV32 XIP compiler
  from ~/toolchains/s31-linux-kernel-gcc-14.1.1 and -j3.
- Do not interpret D68 physical PASS as reception. Guards and rollback pass.

## Historical D68-C plan (completed above)

A standalone, separately flashed ESP-IDF reference must prove actual
passive channel-7 beacon reception and capture the identical v1 vector.
No association, active scan, deliberate TX, probe request, or radio forcing.
Official calibration itself may emit RF. Record exact SDK/PHY version,
chip revision, XTAL, channel, firmware SHA and flash rollback. Restore
original flash with full digest and runtime verification. Keep W510
independent reference monitor, no kernel capture drops.

Cached prior IDF oracle (commit 08e0d30a) is calibration-only, not a
receiver proof. It used LPCON clock 0x7 vs Linux 0x4 (Wi-Fi power
and coexistence clock bits absent on Linux). PMU clock and power words
also differ; RX DAC intentionally off. Compare causally identical
operating phases, not calibration vs RX; do not write speculative
PLL or clock bits. Audit source and native D68 read-only vectors first.
If the IDF receives and vector diverges, isolate the first meaningful
difference; if equal, investigate opaque PHY/BB/AGC or BB→DMA separately.

No complete ESP-IDF installation was found on Linvora-dev or W510.
Partial S31 SDK headers/libs and prior oracle ELF are in
~/deps/archives/esp32s31/orion-20261202/bancada-s31.tar.gz. Use pinned
official sources and budget disk carefully; avoid unnecessary full
checkout on limited Linvora or heavy builds on W510.
