# D93 — isolated MAC hardware-beacon reload

Physical 2026-12-11 BRT, D90-C capacity-1700, D92 disabled.
Explicit DT gate esp,phy-mac-rx-beacon-reload-d93, mutually exclusive
with D92. D91 receiving ELF named reload leaf. Only final RX CTRL
enable word changes 8005b000 -> 8805b000, disable to 0005b000.
Not a claim of exact vendor startup ordering. Earlier D63 unchanged.
Exact paired endpoints, existing TX isolation, DMA pinning, inverse.

Host checkpatch clean. Focused model five scenarios (normal, dropped
enable, dropped disable, legacy partial enable, beacon-only partial
enable), all passed; 13 D90C/D92/D93 parser tests passed. Full legacy
optimized/ASan/UBSan 138 markers, no missing D92 markers.
Kernel image sha256 0f4735afa9528a964b93fdc641f9dd835a7ad155a39303a9744e6097f6c1bae4.
Package 49a6be33ffafcaad9ad9d57e53793494b495a362f0316d83c744c541c46808d9.
Full candidate 362617e44bb12f74f5f0b0b96bd0b2b0c4668c3f3895fafb5b0c06774df739c7.

D93_BEACON_RELOAD_PHYSICAL_PASS RX=UNVALIDATED. Enable pair
8805b000/8805b000; disable before 8805b000/8805b000, after
0005b000/0005b000, verified=1. Requested hold 200000 us,
elapsed 420513 us, disabled_verified=1 analog_restored=1 pinned=1.
Zero descriptor or buffer changes; all four tails zero; BRX low10=0.
1817 external reference beacons, zero kernel monitor drops.
Full original 16 MiB flash digest verified; restored runtime and UART
free, launch/bench status 0. Five USB disconnects on sibling 2-5.2,
not hub or UART 2-5.3. Power controls restored.

W510 private evidence qualification-20261204/d93-beacon-reload:
- candidate.uart 6e6fbef462d4d23c72cfe054186791401d1645878f572b91d54307b42b8d016b
- owner.log c7d3aa705d6fa75fa41859dd29cc84a40daa8e2682239cfd50347912fb89a229
- bench-run.log 45bc10edf7eddf9e0e00a6e9d9b88b2d50b16f2db29129ac77f7297945f666ae
- monitor-summary.log 8208ee1c8c97619b76539a5c7fc979fc25ab05b6974d46d819036172eb180ec1
- usb-kernel.log 8276cea2eda4a5d1b453a5fe0411d875af300a66e102284d36337f0e3f1d2d3b

D93 is a qualified negative experiment. D94: audit policy fields
individually; q3 native final 3e440 versus receiving 3c000 differs
only by 2440, exactly the reference hal_init clear mask.
Do not infer safety from bit clearing alone. Prove field semantics,
TX response isolation and guarded inverse before writes. Do not copy
q0-2 full words or enable opaque HE tables.

Kernel experimental commit: `4b228520d36fe2e0c910b706dbed21b6642dc5f7`.
