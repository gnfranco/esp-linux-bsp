# D94-B — combined MAC RX format and hardware beacon reload

Physical test 2026-12-11 BRT, complete D90-C capacity-1700 path.
Explicit esp,phy-mac-rx-format-reload-d94, refuses individual D92/D93
gates and requires all inherited prerequisites. Q3 remains unchanged
(D94-A NO-GO). No policy, TX, clock or geometry changes.
D92 format set 00280100 -> 00280101 before RX FE release; D93 CTRL
enable 8805b000; disable 0005b000; format restored 00280100 after
FE inverse. Existing full guards and terminal pinning.

Host five combined cases, optimized and ASan/UBSan PASS, including
dropped enable/disable and partial enable; 17 parser tests passed.
Strict checkpatch zero findings. Full regression 140 markers,
zero missing. XIP SHA256
ebe9c3c7d21cbd91ad50fab50e735a9c9dcec20db8f62c11d758f538cab4845a.
Package da9b2821e6563e68a3ab4522bbcc3e30a5c672c31d8ded200becf9449c52e932.
Full candidate 3e6ac7d07729de546de023d43ca5a5e7a10b240f7ee0611741d849a02143a81f.

D94_COMBINED_RX_PHYSICAL_PASS RX=UNVALIDATED.
Format paired set/restore verified, CTRL enabled pair 8805b000.
Window requested 200000 us, elapsed 431947 us, disabled_verified=1,
analog_restored=1, pinned=1. Zero descriptor or buffer changes,
four zero tails, BRX low10=0. 1137 external reference beacons,
zero monitor drops. Flash original full digest, restored Linux and
UART free PASS; launch and bench rc=0. One USB sibling 2-5.2
disconnect, no hub/UART disconnect reported.

Private W510 evidence qualification-20261204/d94-combined-rx:
- candidate.uart 068a6c784c550eec4b739dc40ec39a917c18b366a473f0fa2ce746e34bb663db
- owner.log 6bdf6831bdc7a5b59fd57fe8e12377207d43064caae00611407ab420958b2409
- bench-run.log 45bc10edf7eddf9e0e00a6e9d9b88b2d50b16f2db29129ac77f7297945f666ae
- monitor-summary.log 6a1035cbe1627d1a306c9ab2208d421339648b03b6d57576607668648580c564
- usb-kernel.log ba1f4fd866d6e665dd5f92db91a465a2a866897e9b8de2677ae1a16278ebc0b8

Combination insufficient for native reception. Zero BRX/MPDU/DMA
does not locate the first failing stage. D95 target: new independent
early PHY/BB witness, positively controlled in the exact receiving
reference; do not reopen D79 CCA arm or D84 saturation no-go without
new evidence. No arbitrary writes, no upstream PR.

Kernel experimental commit: `3bc88e6d9c90da5f08d21dd35207095cda27dc76`.
