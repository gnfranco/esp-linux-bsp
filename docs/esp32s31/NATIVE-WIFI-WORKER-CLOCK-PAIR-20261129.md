# Fixed FE DATA and vendor BB open/close characterization

Continuation of NATIVE-WIFI-WORKER-FE-CLOCK-20261129.md.
Linux parent 78867a453d1768417acad24e663fecb75d22d1be,
BSP parent 06de41209f2d3ed8d72552e06804927b6e6f4d53.

The vendor opening routine writes decimal 487 (0x1e7) to
FE+0x400 and all ones to BB+0x80. The prior physical
preflight observed FE DATA=0x187 and BB+0x80=0, with
WIFI_APB enabled. Pinned vendor closing routine writes
zero to the BB word. This supplies a measured baseline
and fixed vendor operand pair, not proof of ordinary
read/write semantics or reversal of all side effects.

Default-off esp,phy-clk-pair requires the FE-clock profile.
No new physical aperture or default DT change. After
previously qualified FE bit1 transition (this experiment
uses different order from vendor opening), original
owner/generation and deadline, require exact zero BB
baseline and stable prior FE/PMU/analog/grant checks.
Record attempted FE DATA write before 0x187->0x1e7;
verify all expected snapshots and BB still zero. Recheck
deadline, record BB attempt before fixed vendor all-ones
write, require stable readback exactly all ones under
WIFI_APB and full resource grant. All-ones read is not
proof of individual bit semantics, so require return
to zero in the independent expiry path. Expiry reverses
BB using vendor zero operand and checks zero, then
restores saved FE DATA=0x187 rather than vendor close's
zero, then normal FE bit1 and prefix release. Partial
expiry before BB store also supported. No arbitrary
address/value and no undocumented PMU low-nibble write.
Quarantine on loss of grant or uncertain readback; retain
attempted state. No claim of RF quiet or active RF grant.
Actual vendor instruction stream still stops at first
ROM clock-opening call. Bias baseline reads remain pending.

Host exact-function model normal and ASan/UBSan PASS:
order, disabled profile, stale, nonzero baseline, partial
deadline, grant loss, restore drift, write ignored and
masked write readback. The last two model cases require
fault/pinned owner rather than assuming ordinary RW.
Prior four lease tests sanitized PASS. Old FE-clock app
reproduced byte-identically. Strict checkpatch 0/0/0.
Kernel build PASS 25.83s, XIP 4261580 bytes:
f0d8e322b66ac88c29cd2e8297cea53c17289be9fe9af8b65a4dd77fdc140dd3.
DTB 12242 bytes, 46 bytes remain in existing span:
4972fbeb890ac84e3cf02e373b1a09dac953673c974fb22196b6c50f2eaf3df1.
Delta:
0fbbd85a83e8349302d25d5cb41ffdbe9aef43a3c6fdea652984140446b24126.
Worker stripped:
58fce12cb8e89387ea9902e8790823227e21bbced58ea7361253d9ba82c0c37a.
Worker gzip:
a84495fc0e4dfb44e66147d3103ff4263dd9169862e898ed1646e7687f6dc7a3.
Private artifacts linvora-dev runtime-worker-clock-pair-01.
Direct implementation based on previous Codex research;
no new Codex invocation.

Next: if pair works, determine whether exact vendor
PMU+1c OR 0x0040000f is ignored or latched; SDK reserves
bits3:0, no inverse verified. Bias read-only transaction
may be qualified separately (slave 0x6a regs0/1) using
existing master1 selector and bounded wait, preserving
actual command latch via a final qualified BBPLL read.
Do not conflate BB open/close readback with full PHY init.

## First physical attempt and corrected expectation

Orion s31-runtime-worker-clock-pair-20261129:
verified FE DATA=0x1e7 after write in generation1,
then fixed all-ones operand to BB returned 0x3fffffff,
stable under the full resource checks. The first
kernel expected all ones, quarantined the owner
and terminated the diagnostic before normal expiry.
Preserve rc1; no physical zero write/recovery was
attempted in that session. Exact recovery spans and
five slots restored, recovery runtime PASS, UART free.
Observed BB readback does not establish independent
bit writability or the behavior of bits31:30.
The second candidate changes only expected BB readback
to 0x3fffffff (including the reversal precondition).
The vendor operand remains exactly 0xffffffff.
Model now simulates the observed value and refuses
all-ones, zero and other masked results. Normal and
ASan/UBSan PASS. DTB and app unchanged. Kernel build
PASS 30.29s, strict checkpatch 0/0/0.
XIP 4261580 SHA256
a0eab44d6ff4fec3cfcab998f9f84cf8d269d9bc20fd4d8843df837cb612c65c.
Delta from first candidate SHA256
f17a457e1fede50aac4a98549b5f81cef5be09ecfe6eeb45492d92573ba3ccce.
Private artifacts linvora-dev runtime-worker-clock-pair-02.

Bias read design for the next physical bundle (not implemented
in this candidate): original RF init call order is open FE/BB,
bbpll_cal(1), bias_reg_set(1), open_i2c_xpd_new(1), delay10us,
PBUS clear, timing/BBPLL/ADC/I2C init. The measured bias route
allows a read-only preflight independently of active RF. Under
same mutex and exact full-grant check, verify reference latch
and select 0xffbd (BIAS slave, master1). Use two reads each
of commands 0x006a and 0x016a with WR clear, bounded idle
completion and exact command echo excluding returned data bits
23:16. Require repeated data and verify the full controller
sample around every command, including idle arbitration and
no burst errors. No writes to bias registers in this preflight.
Restore selector, select BBPLL 0xff7d, issue the qualified
0x0866 read and restore original selector 0x2d. Compare final
entire analog sample against prior except legitimate returned
BBPLL latch, update held observation only after full proof.
Deadline must cover the bounded transactions; uncertain
completion quarantines, never resets or replays CTRL1.
Subsequent vendor BIAS writes must use measured byte baselines
and verify reversal; power changes to PMU+0x208 require a
separate explicit power-state journal. This plan has not
yet been physically validated.

## Physical retest result

Linux 0adcb5394f79d200c6a0dcf994ea37990b21c066 published.
Orion s31-runtime-worker-clock-pair-retest-20261129.
Exact corrected kernel, unchanged DTB/app verified.
Two hart-pinned actual vendor RF-init entry trials:
FE DATA 0x187->0x1e7, BB write 0xffffffff readback
0x3fffffff, independently at deadline BB write zero
readback zero, then FE DATA restored 0x187 and prior
FE bit1/prefix reversed. Both sequences PASS. Do not
infer individual bit function from the observed mask.
Three PREPARED generations restored IDLE, elapsed
1123/1112/1010ms, cumulative SAR checks 2793/5519/5860.
Six BBPLL reads, prior frequency/XTAL/TXRX checks,
PM veto, clean unbind, LP/PAU restore, rebind refusal
PASS. Candidate rc0, exact two spans/all five slots
restored, corrected runtime reset PASS, screened log
clean, UART free, FINAL_STATUS=0.
Both attempts archived privately and verified at
runtime-worker-clock-pair-02/evidence-summary:
bb6749de3cf9c75f26d8c61741a733dd5828aaac8ae3e7206b0a884813efb502.
Remaining clock-opening operation is PMU+0x1c low
nibble, already active bit22. No full ROM return,
bias transaction, complete RF calibration or scan yet.
