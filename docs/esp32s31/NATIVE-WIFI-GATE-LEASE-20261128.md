# S31 Wi-Fi independent clock gate lease (2026-11-28)

Continuation of NATIVE-WIFI-PLL-SOURCE-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
34a7da3c377c0979146f93de38568c05e06bc7ea.

## Codex and supervisor review

GPT-6.2-Astra medium via Codex wrote the nested transaction and
passed checkpatch, then hit timeout 124 during further review.
Supervisor independently rechecked the pinned register manifest
(all ten source files, SHA256 and Git blob), narrowed the scope
to independently controlled bits, and built the full XIP and
DTBs (status 0, no warning/error lines, checkpatch 0/0).
No FE writes: SDK common/private FE functions only enable on true,
not symmetric disable. No main BB group 0x17b: SDK requires BB
reset pulse before enabling that group. No MAC, BT, COEX or reset
writes. No analog I2C changes, PHY or vendor execution.

## Narrow transaction

Opt-in esp,modem-gate-bench nested inside previously qualified
ICG and PLL source leases, boot only. Exact CLK_CONF1 baseline 0,
staged independent gates from pinned modem_syscon_reg.h and
modem_clock_impl.c: WIFI_APB bit10, WIFIBB_44M bit2,
WIFIBB_80X1 bit7. Combined 0x484, expected acquisition
0x400 -> 0x404 -> 0x484 and reverse restore 0x404 -> 0x400 -> 0.
The existing mutex and exclusive named MMIO resources serialize
Linux-side access; no proof of exclusive firmware ownership.
Each step verifies actual register word and PLL/ICG/PMU/IRQ
policy, silicon IDs and other checked gate registers. Journal
attempt before writing; restore reverse order, reject drift
outside owned bits. Uncertain restoration latches fault and
retains source/map prerequisites; reboot required. No physical
fault injection or clock frequency measurement. This is a gate
readback experiment, not evidence of full baseband or PHY init.

## Build artifacts

Private wifi-gate-bench-01, full Kbuild status 0.
XIP 4310796 bytes SHA256
b8034d080758fed54eae89d144959e93201f57985a771f50bf70adb214b9ee78.
DTB 11283 bytes SHA256
6dce3e63bbba4817803312095e7bfcbef44fe0ab883362b41bd655bf3ec37130.
Delta against previous PLL image 50154 bytes SHA256
792e8a863e5a05d398803bca39ddb2a8acc9d18969cc3f44408d56f30f0a12f3.
Manifest and reconstruction verified. Single new DT property
relative to previous bench overlay; common DT remains disabled.
Existing exact rollback spans DTB 12288 / XIP 4313088 cover image.

## Physical result and rollback

Original five flash components and exact DTB/XIP erase spans
verified before candidate write; candidate independently verified.
Actual UART boot sequence: both MAC120/PWR122 physically masked,
ICG maps acquired and selector code2 switch1, HP MODEM_CONF=0x3d,
PMU CLK_STATE3=0xffff0000. CLK_CONF1 held 00000400, 00000404,
00000484; restored 00000404, 00000400, 00000000. PLL source then
restored to 0x25, selector and maps restored to original zero.
One boot and one gate acquisition sequence, sampled twice by
harness (not two separate acquisitions). No unexpected IRQ delivery.
RV32 Linux 6.18 CramFS, both harts online, eth0 present, USB devices
listed; no traffic or USB data transfer regression and no clock
frequency measurement. S31_WIFI_GATE_BENCH_PASS, candidate status 0,
no screened kernel faults. No PHY/RF execution.
Restored exact DTB/XIP erase spans and all five original slots,
explicit reset confirmed original runtime, both harts and eth0;
no screened faults. UART free, FINAL_STATUS=0.
Evidence archive 20569 bytes SHA256
 e0c8077c9c022b3f3d93c8ccd6caf82005bcd09c1cae969a8042df3c6b320136
replicated and manifest-verified in private wifi-gate-bench-01.
Raw UART retained on Orion s31-wifi-gate-bench-20261128:
candidate 47515 bytes SHA256
206c1135172f1b5ab479d1a83656effbd769ba6d4f55f622fabc3212ea521c9e;
restored 25767 bytes SHA256
8524d70035e2cae057903dc87ab80856b8ad42339b78aa6bcd92f185d934f464.
No raw logs or vendor code published. No upstream PR yet.

## Next increment

Qualify the BB reset pulse and remaining 0x17b gates, and FE
common/private 0xa000/0x384000 with explicit ADC/shared-resource
ownership and safe quiescence. The current gate lease deliberately
excludes these. Confirm calibration's extra BT/802154 dependencies,
analog I2C, memory/DMA, ROM/OSI and IRQ delivery before invoking PHY.
