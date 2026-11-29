# Physical vendor FE bit2 prefix and RF-init entry boundary

Continuation of NATIVE-WIFI-WORKER-XTAL-20261129.md.
Linux parent 3b2e6724469d81fb53a9f8555f1d78c68582917e,
BSP parent b6b9725d81266d47e7a5f359e97effe414ae2501.

Compact default-off esp,phy-rf-prefix requires the existing
worker-read and all earlier restricted resource gates; mixed
legacy stage flags are refused. Enables the four existing
worker prefix stages plus fixed READ_RF/SET_RF. Prior DT
profiles remain available. No default DT or partition change.
Candidate DTB 12128 bytes, 133 bytes smaller than XTAL build,
160 bytes remaining in the existing 12288-byte span.

READ_RF obtains the actual FE+0x800 word after verified XTAL
store, with frequency stage3, TX/RX forced off, analog idle
and full resource grant. Require stable word, not all ones,
bit2 clear. SET_RF admits only saved word OR bit2; no other
requested bits. Original owner, generation, deadline, order
and duplicate checks. Record attempt before store, verify
readback and previous resource predicates. Deadline owner
restores saved word before releasing XTAL/frequency/TXRX
controls. Uncertain grant or readback quarantines; outstanding
attempt blocks clock reversal. This qualifies a scoped vendor
control-word transition, not RF quiet or general RF permission.

Actual register_chipv7_phy instruction stream resumed at
+0xf6 and +0x102, fixed mediated load/store, and continues
into actual phy_rf_init until its first ROM call
phy_open_fe_bb_clk at 0x2f80131c. Exact return PC
phy_rf_init+0xe; intentional SIGILL, exit77. ROM not executed
and RF calibration not completed. No operational power profile.
Old XTAL executable reproduced byte-for-byte.

## ROM read-only research

Orion s31-rom-rf-init-20261129, fixed BusyBox devmem reads
on corrected recovery kernel, identity ECO0, 64 words per
routine, twice equal, no writes or ROM calls, same boot ID,
screened kernel log PASS, rc0, UART free.
Verified snapshot SHA256
1af6f7679eaf2d2668474c5030d8fd7868fc686a3ce0067e270c22209549ed74,
gzip SHA256
14cb1f6c8525c120376add0e8b552fbe5b20547b173d881b9ce781ffff78f53e.
Verified duplicate privately on linvora-dev. Independent GNU
RV32 disassembly; audit script pins five samples and map.
3/3 mutation refusals. Samples extend beyond routine ends;
do not infer all adjacent code is executed.

phy_open_fe_bb_clk (2f823ec0) writes FE+0x400=487,
ORs bits1:0 at FE+0x800, writes all ones to 0x20107c80,
and ORs 0x40000f at PMU+0x1c. Requires qualification
of new BB aperture, write semantics and PMU ownership.
Do not replay these writes blindly.
phy_bbpll_cal(1) (2f827dbc) selects bits3:2 of analog
CFG 0x2010f818 to 2; argument0 selects 1. This is
mode selection, not evidence of completed PLL calibration.
phy_i2c_clk_sel (2f829f1c) updates timing fields across
analog master registers; phy_i2cmst_reg_init (2f8276c4)
selects CFG bits10:9 and sets bit6. pbus_clear (2f824572)
calls further helper routines; their body/side effects
still require qualification. Next bundle should cover
clock opening, analog mode/timing and bias/power with a
separate active/shutdown ownership contract rather than
assuming the restricted prefix permits vendor RF execution.

## Build and tests

Kernel build PASS 24.71s, strict checkpatch 0/0/0.
Expanded exact ioctl/restore model PASS normal and ASan/UBSan,
including invalid order/value, expiry, drift and independent
restoration. Previous four lease selftests sanitized PASS.
Direct implementation, no Codex run.
XIP 4257484 bytes SHA256
3a1b6eabcbfd06f4dc8a4e8cb9a7ca9d4e81d0a294b705a93d383c6bd1fd3589.
DTB 12128 bytes SHA256
cbfd6965558d52a047f1fb895cd1ff5995ec45f69f6f9c58a4a25dde6b9da664.
Delta SHA256
5bf0bc4060a2a99dd8e050ee11bcefa555cca88f4aa05269be1e23d536f4d2c3.
Worker stripped SHA256
64c370b9945103868c2e876dea80722187d65554f36ad9b39bc4e278c95cbf48,
gzip SHA256
2e3abcb334c89510a123637d7dacba9650e8ee0d3343b1540fad3c6da647e290.
Private artifacts linvora-dev runtime-worker-rf-prefix-01.

## First attempt and corrected diagnostic executable

First attempt with initial executable performed physical FE
bit2 store from observed 00000001 to 00000005, verified
readback, but exited without the expected RF entry marker.
Root cause in the userspace diagnostic handler: the earlier
generic SIGILL branch matched the next ROM entry even after
the frequency-stage sequence had completed, and refused
the unknown entry. Restrict the earlier handler to
freq_stage<3 in RF-prefix mode so the exact new RF-init
boundary can be checked independently. No kernel changes.
First harness status1, exact rollback spans and all five
recovery slots restored, corrected runtime reset PASS.
The first run did not complete the deadline-restoration
or PM/unbind checks. Preserve first attempt evidence.
New executable, v2, stripped SHA256
878beeabab02a21abcb0c01cd7132aed169249c61e1ad78c8796180345e01fb5,
gzip SHA256
9f4032a8662511d865d8d3fa2d90d41a41cff19b5fe0ad9b2d3b8077acb79338.
Retest uses unchanged kernel and DTB.
Harness now redirects application stdout/stderr to tmpfs
and retrieves after process exit, rather than trying to
reassemble markers interspersed with asynchronous printk.

## Further dependency findings

phy_bias_reg_set invokes phy_i2c_writeReg with block106,
host1, reg0/1, values175/127. This is a genuine analog
write boundary, not covered by the existing BBPLL read.
phy_open_i2c_xpd_new manipulates PMU+0x184, +0xf0 and
+0x208, then calls ROM phy_wait_i2c_sdm_stable. The
existing exact PMU analog policy 0x40000000 cannot simply
be reused as a general active-RF grant. Need specific
journal, ownership and recovery semantics.
The pinned SDK PMU register header confirms +0x1c is
PMU_HP_ACTIVE_HP_CK_POWER_REG, including BB I2C power
bit22; need reconcile the full mask 0x40000f before write.

## Physical retest result

Linux 11a2cef9a63a8896267174883f520cd8e5a8b822 published.
Orion s31-runtime-worker-rf-prefix-retest-20261129.
Exact v2 digest verified; two actual vendor RF-init entry
markers, both hart-pinned children passed admission,
mediated prefix and exact first ROM call boundary.
Two physical FE stores 00000001 -> 00000005, both
restored by independent deadline owner to 00000001.
Three PREPARED generations restored IDLE, elapsed
1064/1078/1030ms, SAR checks1303/2539/2880.
Six BBPLL reads, prior frequency/XTAL/analog-idle/TXRX
regressions, stale-read refusal, PM veto, clean unbind,
LP/PAU restore, rebind refusal, same boot ID PASS.
Separated application output solved UART marker
interleaving in this run.
Candidate rc0; exact two spans and all five corrected
recovery slots verified, corrected runtime reset PASS,
no screened kernel faults, UART free,
FINAL_STATUS=0, elapsed189.89s.
Both attempts and ROM read evidence replicated privately:
36878910b700033d8c5322dcc899dab6dbb100cc34322069e301e9fa6882dc38
(evidence-summary.tar.gz SHA256).
RF init entered but the first actual ROM clock-opening
operation is still guarded. No complete RF calibration,
PHY return, Wi-Fi association or scan.
