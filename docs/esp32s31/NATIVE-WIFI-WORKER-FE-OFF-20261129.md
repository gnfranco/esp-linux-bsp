# Scoped physical TX/RX control sequence and independent recovery

Continuation of NATIVE-WIFI-WORKER-BB-STORE-20261129.md.
Linux parent 091f543412ca2e98e564000295a148c990465789,
BSP parent ea86935d53b87033fce3d822a95797c062279a2c.
Default-off esp,modem-runtime-worker-fe-off depends on the
BB-clear profile and all previous restricted owner gates.

S31_PHY_WORKER_FORCE_FE allows only the ordered, exact values
from the actual pinned phy_force_txrx_off_new(1) path. Requires
a successful BB zero store and fresh FE read for each step.
The kernel owns the stage journal independently of worker
lifetime. No arbitrary register/mask, mmap, direct physical
ROM call or RF-active vendor session. Initial FE reference
must be 00000000/00000000/00800050, BB_CFG double zero.
Stage0 ->1 writes 00800850, stage1 ->2 writes 00800a50;
each store is recorded before issue and followed by 1us
kernel delay, double-read of the FE words and BB_CFG,
full runtime grant check and exact expected values.
Reject wrong stage/value, missing read, stale generation or
deadline. No retry through an uncertain grant.

Expiry, not worker release, owns reversal. If early, rearm
without reversing while the session can still be used. On
normal deadline, stage1 or stage2 ->3 writes 00800250 then
stage3 ->0 writes 00800050, matching the vendor release
path's 0x200 then zero in bits11:8. Full baseline and grant
checked at each step. Retain the attempted stage on
uncertainty, quarantine and pin resources; quiet predicate
refuses clock reversal with a nonzero FE journal stage.
After restoration the existing analog/FE/BB snapshots and
clock journal are verified. No claim that control readback
alone establishes RF shutdown or all side effects absent.

The fe-off build continues the actual vendor instruction
stream from the mediated BB store into the real force-off
routine. Exact FE load/store encodings at offsets 0x32/0x4a
and 0x56/0x68. Both FE and BB pages remain PROT_NONE,
the kernel performs the fixed stores. ROM delay entry
0x2f80003c also PROT_NONE; replace only the matched call
with a0=1 and exact return address, because each kernel
store already performed udelay(1). The second matched
delay trap terminates the child. No real frequency reset,
no analog reset, no real RF calibration.
Previous bb-clear build reproduced byte-identically.

Model test extracts exact ioctl and FE stage functions:
21 previous negative conditions plus 10 FE conditions,
partial/full restore with absent owner, grant loss before
and after store, wrong order/value, expiry and drift.
Normal and ASan/UBSan PASS. Four previous lease selftests
sanitized PASS. Strict checkpatch 0/0/0. Kernel build PASS
24.67s. Direct implementation, no Codex run.
XIP 4253388 bytes SHA256
057594af0fe569b4cc363d5502dd74104944ecd955c5091c7eec0452a0d0c8f6.
DTB 12188 bytes SHA256
e007da3c978c6de0175ca6661f19d265217447a8f1d2d2a9f3e14ea361b081e3.
Delta SHA256
24f7f7f7924502ffe7217f15045af9c2e12d2f14e09436811a25ebab047eb7c0.
Worker app stripped SHA256
71435cdc25141b166271416bfee046ab93f582ed5416cda6dcd242034080d894,
gzip SHA256
aad8426f1e70700b4c890e3aa60f566d65db35c5da0fe6ed583bda204a35ebbb.
122 ROM assignments, no new physical ROM mapping.
Private artifacts at linvora-dev runtime-worker-fe-off-01.

## Physical validation

Linux c436306f92fc67cc19ab95e18c1137611749928c published.
Orion s31-runtime-worker-fe-off-20261129. Exact payload digest
verified. Both hart-pinned children followed the real vendor
instruction stream through both FE stores, with both matched
delay traps and no further physical ROM call.
Two forward sequences, two independent deadline reversals,
eight physical FE stores with verified readback total:
00800050 -> 00800850 -> 00800a50 -> 00800250 -> 00800050.
Both workers exited before reversal; the kernel retained
the generation and journal. Partial-stage restore exercised
in host model only, not physically injected. Three PREPARED
generations restored IDLE, elapsed1055/1031/1016ms,
cumulative SAR checks563/1059/1400. Six BBPLL reads,
three stable FE snapshots after restoration, admission,
stale read, PM veto, clean unbind and LP/PAU restore PASS.
Candidate rc0, exact two spans and five corrected recovery
slots verified, corrected runtime reset PASS, no screened
kernel faults, UART free, FINAL_STATUS=0, elapsed191.73s.
Verified evidence archive SHA256
5426999c8ab06863fd59d8067ce5489f3820ebbf991c9d5ba11391cedac8cff0,
replicated privately at runtime-worker-fe-off-01/evidence-summary.

Next: qualify frequency module resetn ROM body, scoped
frequency disable and analog-master reset prerequisites.
Then continue the vendor entry, without general RF permission
until actual active/shutdown ownership is established.
