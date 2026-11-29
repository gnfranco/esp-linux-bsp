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
