# BIAS unchanged full-check control

Linux f9b21f4c2ad087a41c4ea714855006bc00192e61; BSP parent 3ec7ce08d7f94cd1f7ee5581ecee5b8e3b43f4da.
Follow-up to failed BIAS bit3 physical trial. Separate default-off
mutually exclusive esp,phy-bias-ctl1 profile, ioctl BIAS_CTRL.
Identical full-check path, stage order, deadline predicates and
quarantine as bit1 profile; the first changed-value store is
replaced by fixed reg1=0x77. Both reg1 stores are 0x77; reg0 is
unchanged. Guard verifies BIAS_BIT1 is refused with ENOTTY and
duplicate BIAS_CTRL returns EALREADY. No arbitrary operands,
no PMU write or RF permission. Failure-only diagnostics retained.
Repeated full injected-fault matrix for the control, 12 model
groups PASS normal and ASan/UBSan; strict checkpatch 0/0/0.
Kernel and guard build PASS; prior bit1 guard byte-identical.
XIP SHA256 a8b1b48fcb80392a6c3f676cfd40c596645732b93d4da51e5cbca74458615f80.
DTB SHA256 c4ac3029c57651e02f041198c726c10185ec8d2c05e3bd5aaf3dce2ce847c7bf.
Guard gzip SHA256 52868c7073d224d52ba893339d1d8b85aa3882b1dc1d4bfaf4ccf8af9df4a2a1.
Private artifact directory runtime-worker-bias-control-01.
Physical qualification pending. No changed-value repeat authorized
by this control alone; PMU and RF still blocked.

## Physical control qualification

Linux f9b21f4c2ad0 / BSP af2234b. Both hart-pinned sessions
passed prior BIAS_READ/BIAS_TEST and new BIAS_CTRL, with reg0
0x77, reg1 0x77 after each of two identical stores, BBPLL
latch 0x00c10866. Changed-value ioctl was refused. Dwell
1120/1100/1020ms; cumulative SAR 7858/15649/15990.
Full-check control operations took approximately 212/211ms
between BIAS_TEST and BIAS_CTRL success markers. Previous
changed-value attempt failed after approximately 200ms.
The strengthened control path is therefore operational on
both harts without changing BIAS. This is not conclusive
proof of the specific failure cause or electrical reversal.
No changed-value trial repeated; no PMU or RF authorization.
Candidate rc=0, rollback exact two spans and five slots,
stable runtime and both harts/eth0, UART free, FINAL_STATUS=0.
USB storage present; boot log reports alternate GPT invalid,
primary GPT used. No USB media modifications attempted.
Evidence archive SHA256
b724645105afe18dc5d1012624c5ca20fa875c7993b704a9bacc69c1b8f81104.
Copies verified on both hosts. Next: review vendor order and
BIAS semantics; localize changed-value-specific failure using
bounded diagnostics, only after reviewing recovery contract.
