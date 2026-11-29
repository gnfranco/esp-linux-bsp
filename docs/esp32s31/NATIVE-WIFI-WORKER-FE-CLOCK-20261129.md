# Isolated FE clock bit and Wi-Fi BB+0x80 observation

Continuation of NATIVE-WIFI-WORKER-CLOCK-AUDIT-20261129.md.
Linux parent 22f82fae249f58f346d42dcd52e9275758179012,
BSP parent 48653d95b09bc956c1ba18d74f91859bb6d68a50.

## Correction and evidence

Correct the previous report's decimal/hex error: vendor ROM
stores decimal 487 = 0x1e7 to FE DATA+0x400. Physical
snapshot 0x187 = decimal 391, so this is NOT already set.
The difference is mask 0x60; no FE DATA store in this test.
ANA+0x18 mode bits3:2 already 2; PMU+0x1c bit22 already set.

Codex CLI read-only review at rf-clock-contract-01, timeout
300s, exit0. Review used exact prior samples, private ECO0
ROM disassembly, libphy.a and SDK. Independently checked:
linked phy_close_fe_bb_clk writes zero at FE+0x400 and
BB+0x80, clears FE+0x800 bits1:0; it does not restore
the saved baseline or PMU+0x1c lower nibble. No qualified
inverse for the reserved PMU bits3:0. BB+0x80 retention
membership is not proof of safe write/replay. Vendor archive
phy_debug.o:phy_reg_check tests WIFI_APB gate at
0x20109c14 bit10 (+0x178) before reading each word in
0x20107c00..0x20107d4c (+0x1c6). This establishes direct
CPU read precedent, not write semantics. Use that explicit
predicate alongside all inherited grants. No BB write or
PMU low-bit write, no actual clock-opening ROM return.

## Candidate

Default-off esp,phy-fe-clock requires prior clock audit.
Claim exactly four bytes at 0x20107c80 using named resource
bb-clock-observe, with previous exact DT resources retained.
Only fixed FE_CLOCK ioctl, original owner/generation/order
and deadline, successful clock preflight, exact reference
FE400=187 FE800=5 PMU1c=5dc00000 ANA18=2100e408
PMU208=40000000. Verify stable paired BB word after checking
the complete grant and WIFI_APB gate. All ones is ambiguous:
log value, return EOPNOTSUPP, do not change FE. Otherwise
record attempted bit1 change and write 7 to FE+0x800.
Repeat full five-word audit except expected FE value and
check stable BB word, full grant and WIFI_APB. At expiry
restore 5 before previous clock snapshot and bit2 reversal.
Any divergence or lost grant quarantines. This is scoped
control-state recovery, not RF quiet or general RF permission.
Keep actual vendor worker stopped at first clock-opening ROM
entry. No active RF, no completed calibration, no scan.

Expanded exact-function host model normal and ASan/UBSan PASS:
wrong order, disabled profile, stale, all-ones BB, PMU drift,
WIFI_APB loss, duplicate, BB drift on restore and grant
loss. Prior four lease tests sanitized PASS.
Strict checkpatch 0/0/0, kernel build PASS 33.96s.
Candidate XIP 4257484 bytes SHA256
ff2a12764afde2ac45db3e05ace978a36cd0086042538500604331e81c13be9a.
DTB 12213 bytes SHA256
96cde992897b84eefde2e957be61b125e3d1e3953cf24029cd0c7f24c1589b62.
Delta SHA256
b351a31d6ac0ca343b0f9584d04393d952c9c1daedb9872af462485ce1cc7f8e.
Worker stripped SHA256
2cfaf3157e7c30a92b9931c99daacc81e6df6d9ec86c0450482e183a69294536,
gzip SHA256
496a2781ee83788c0091ee96ed6ed567337d12523082bed24019e61215ba9e98.
Private artifacts linvora-dev runtime-worker-fe-clock-01.

## Next dependency group

After qualified clock contract: phy_bias_reg_set requires
read/restore baselines for slave 0x6a registers 0,1 before
vendor values 0xaf,0x7f. Exact route ownership and bounded
completion needed. phy_open_i2c_xpd_new(1) changes PMU
+0x184 high16 and +0xf0 bit28 around 100us delay, then
+0x208 bit31 and calls phy_wait_i2c_sdm_stable. Current
grant demands PMU+0x208=40000000; design an explicit
active/shutdown contract rather than weaken that predicate.
Next PBUS helper and ANA timing words +0x24/28/2c,
BBPLL, ADC and I2C-master initialization. Keep TX/RX
inhibited and no regulatory profile assumed.

## Initial harness correction

First attempt Orion s31-runtime-worker-fe-clock-20261129:
candidate flash verified. /proc/iomem showed the exact
new 20107c80-20107c83 claim. The previous harness still
required ten resource claims, so it stopped before the
radio worker. Overall rc1, zero screened kernel faults,
exact two spans and five slots restored, recovery PASS.
Retest uses unchanged binaries and requires eleven claims
including exact new BB word; clean detach must release all.
Codex private log SHA256
57febefe47f8c10f569418e4053d2b6ba5c8918a8b53ea096e0a6e0454ecb468.

Bias source pinning for next round: SDK regi2c_impl.c
SHA256 d464d70912329429bfacdc6b354c609d55e959f4b50eb03d711a07371c5394a0
and i2c_ana_mst_reg.h
5e280fafac6ac82f241d7f2a22f04f06ae539e245d11fe6f9db9620c6ee99808.
REGI2C_BIAS=0x6a, logical bit4, CONF1 selector bit6,
CONF2 route bit8. At existing CONF2=4 the SDK route
algorithm selects master1 (host argument ignored).
Use only fixed register0/1 reads (CTRL1 command
0x006a/0x016a, WR clear); active-low selector derived
from prior qualified mask is 0xffbd. Bound idle wait,
verify command/result latch and stable returned byte;
restore exact prior selector, do not replay CTRL1.
The observed BIAS bytes and potential status drift
are not yet known. Do not infer either from BBPLL
register8 or claim a reversible BIAS write yet.

## Physical retest result

Linux 78867a453d1768417acad24e663fecb75d22d1be published.
Orion s31-runtime-worker-fe-clock-retest-20261129.
Exact candidate payload and all eleven claims verified.
Both hart-pinned vendor workers reached first ROM call
in actual phy_rf_init, observed BB+0x80=00000000 under
WIFI_APB grant, made isolated FE bit1 transition 5->7,
and exited without executing opening ROM. BB word
remained stable before/after and through independent
deadline restoration 7->5, followed by prefix 5->1.
Two complete physical sequences; BB and PMU unchanged.
Three PREPARED generations restored IDLE, elapsed
1109/1087/1026ms, cumulative SAR checks 2043/4019/4360.
Six BBPLL reads, prior frequency/XTAL/TXRX checks,
PM veto, clean unbind releasing all claims, LP/PAU
restore and rebind refusal PASS. Candidate rc0.
Exact two spans and all five corrected recovery slots
verified, corrected runtime reset PASS, no screened
kernel faults in retest or recovery, UART free,
FINAL_STATUS=0. Both attempts archived privately,
verified SHA256:
7888f62518e7d7d71bc1bcdcc5b850d27ac307b7f2ab5934a715f9bf88bd4e37.
Next: FE DATA mask0x60; qualify BB write behavior and
PMU reserved low nibble rather than assuming ordinary
RW; group bias baseline reads and bounded analog steps.
No full clock opening, RF calibration or scan yet.
