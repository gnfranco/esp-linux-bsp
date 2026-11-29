# Physical RF clock-opening prerequisites, without opening clocks

Continuation of NATIVE-WIFI-WORKER-RF-PREFIX-20261129.md.
Linux parent 11a2cef9a63a8896267174883f520cd8e5a8b822,
BSP parent 4b646097ba41465338de2faffb38b5d552a33234.

ECO0 phy_open_fe_bb_clk writes FE+0x400=487, sets
FE+0x800 bits1:0, writes 0xffffffff to 0x20107c80,
and sets PMU+0x1c mask 0x0040000f. The pinned SDK
08e0d30a identifies PMU+0x1c as HP_ACTIVE_HP_CK_POWER
and bit22 as XPD_BB_I2C but omits bits3:0. Its
esp_phy/esp32s31/phy_init_data.c retention table
identifies FE DATA at 0x20100400, FE CTRL at 0x20100800,
BB_BASE at 0x20107c00 with 84 words through 0x14c.
This confirms the undocumented all-ones write target
is BB+0x80; retention membership alone does not prove
ordinary RW or safe replay semantics. SDK modem
i2c_ana_mst_reg.h defines ANA_CONF0 at +0x18, low24
RW, upper8 RO, default 0x00e408. ROM bbpll_cal(1)
selects bits3:2 to binary10. Neither name nor mode
selection proves calibration completed.

New default-off esp,phy-clock-audit requires the RF
prefix profile. No new resource aperture or writes.
Fixed CLOCK_PREFLIGHT ioctl is admitted only after the
actual vendor FE bit2 store, by the original owner
in the matching PREPARED generation before expiry.
Five fixed reads: FE+0x400/+0x800, PMU+0x1c,
ANA+0x18, PMU+0x208. Two identical non-all-ones
samples, full prefix/grant checks before, between,
after. Duplicate/order/expiry/disabled profile
refused. Snapshot stored in kernel until deadline,
when the five words must still match before normal
RF-prefix reversal. Any uncertainty quarantines.
No access to BB+0x80, no clock-opening routine
execution, no analog mode write, no new RF grant.

The actual vendor entry reaches phy_rf_init and its
first ROM call as before. In clock-audit mode the
exact guard invokes the fixed read-only ioctl and
checks duplicate refusal before terminating child.
Previous RF-prefix app reproduced byte-identically.
Expanded exact ioctl model passes normal and
ASan/UBSan, including wrong order, disabled profile,
expiry, invalid read, grant failure, duplicate,
and changed PMU value at recheck. Prior four lease
tests sanitized PASS. Strict checkpatch 0/0/0.
Kernel build PASS 24.95s.
XIP 4257484 bytes SHA256
84073c6f66f8b10eb5a981ed8ade840a450dc047e56c53d397c3dbfc8d8b1fd7.
DTB 12160 bytes SHA256
6c0057758f5edfff2feb72ed5aac38d9d0be5aa6d4a2b1d7b2c35faaa196d187.
Delta SHA256
f4af1f8bfa8829bb4052a904a930b4042de2505a43c0472b1caa50a0402c8006.
Worker stripped SHA256
73e31ef51a3c44e3b60d831d938b7dc61af3eecbdee07f6a3ea01f42c2655ab6,
gzip SHA256
05c19b10ef4b9282aa23a77b9a51b9599bfa6aab13550b36eb75fcd5487bcf0e.
Private artifacts linvora-dev runtime-worker-rf-clock-01.
Direct implementation, no Codex run.

## Physical result

Linux 22f82fae249f58f346d42dcd52e9275758179012 published.
Orion s31-runtime-worker-rf-clock-20261129.
Both children reached actual RF-init first ROM boundary
and completed clock preflight. Identical samples:
FE+400=00000187 (already the vendor's 487);
FE+800=00000005 (prefix held; opening would add bit1);
PMU+1c=5dc00000 (bit22 already set; mask 0040000f
would alter the four undocumented low bits);
ANA+18=2100e408 (upper status 21, RW low24=00e408,
bits3:2 already binary10 as requested by bbpll_cal(1));
PMU+208=40000000 (unchanged).
No new writes, BB+80 not touched. Snapshot recheck and
normal reversal passed. Three PREPARED generations
restored IDLE, elapsed1098/1091/1018ms,
SAR checks1543/3019/3360. Six BBPLL reads, PM veto,
clean unbind, LP/PAU restore, rebind refusal passed.
Application and owner harness rc0.
General log screen detected one USB descriptor timeout
at 7.633771s, repeated in three log captures, before
the runtime RF test. No causal attribution to this patch
is established. Overall bench rc1; do not mark whole
candidate PASS. Exact two spans/all five slots restored,
recovery runtime reset PASS, recovery log clean,
UART free. Evidence archive SHA256
1911944fcbed7b5a8445107b06d014318d95801135ee814662810e0667167f4e.
Verified privately on linvora-dev. Next: determine
semantics of BB+80 and PMU low bits (SDK retention is
not proof), qualify a limited BB observation under
resource ownership, investigate USB timeout separately.
No reflash solely for the unrelated boot alert.

Correction from next review: FE+0x400=0x187 is decimal
391, not decimal 487 (0x1e7). The observed value remains
correct; it does not yet satisfy the vendor's FE DATA
store. See NATIVE-WIFI-WORKER-FE-CLOCK-20261129.md.
