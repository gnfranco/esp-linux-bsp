# D92 — isolated MAC RX format low-byte correction

Physical trial 2026-12-10 BRT; D90-C capacity-1700 geometry and
D91-B exact receiving reference. Explicit opt-in
`esp,phy-mac-rx-format-low-d92` requires the full D90-C profile.
Only 0x20104098 bit 0 changes (00280100 -> 00280101 -> 00280100).
No changes to CTRL, CSI, policy, response or TX inventory. Exact paired
readback, existing owner/deadline/FE guards and terminal pinning.

Host QA: optimized and ASan/UBSan integrated model PASS; 136 markers,
zero missing prior markers; five D92 and four D90-C validator tests
PASS; checkpatch zero errors/warnings/checks. RV32 XIP build PASS.
Kernel image sha256 98516b81e54ee95a32b8a25fe6b43e7d4ba6269e63b647410acc4cdc8c6b7470.
Package 11611d16ab91353bcb625bbd488e5f343facf896d920225aaf78bc506b2451d6.
Full candidate a92e973a9382e1c6f44c2f856d254dfa80068c348544c1bedfcbf8e705a36862.

Physical D92_FORMAT_LOW_PHYSICAL_PASS RX=UNVALIDATED. Both edges
verified; 200000 us requested window, 419844 us elapsed, exact
disabled/analog restored/pinned flags 1. Zero changed descriptor
controls, zero changed buffers, four zero tails; BRX low10=0.
1632 external reference beacons, zero monitor drops. No native frame.
Full original flash SHA256
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
restored and verified; runtime and UART-free PASS; launch/bench rc=0.
Four USB disconnects on sibling 2-5.2, not hub or CP2102N 2-5.3;
power control restored. No claim that all USB devices are stable.

Private W510 evidence qualification-20261204/d92-format-low:
- candidate.uart ada4809cb1522528d9792f89d80887982f32d12c432e92bd189352da32a478d8
- owner.log f6e36c02e85265316f43c4d3558c0eb0ed37746931edcc14bdc9c3e628dd7ef0
- bench-run.log 45bc10edf7eddf9e0e00a6e9d9b88b2d50b16f2db29129ac77f7297945f666ae
- monitor-summary.log 98e0bb1e10a38a331d5fadb3158716097f0378f44e7fbc1e0a4aa2014bf06246
- usb-kernel.log 1ef4ea5bc6258ea7b4253dd15ebf9283e0deb551105299126a36932723eeb022

D92 is a qualified negative experiment, not evidence that the bit is
unnecessary. Next D93 isolate CTRL bit27 (named hardware beacon reload
leaf at 0x40045924 in the D91 receiving ELF), without D92 format change.
Candidate hypothesis: set together with bit31 at the existing final
D75 enable edge and clear both at the existing disable edge, preserving
disabled endpoints. This is not a claim of exact vendor ordering.
Require descriptor integrity, explicit profile, exact CTRL pair/guard,
no new TX/PA/policy writes, inverse tests and no free/replay.

Kernel experimental commit: `09eab0726741f608a16c0b91d6db3368de147a7e`.
