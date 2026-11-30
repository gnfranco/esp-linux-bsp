# Native Wi-Fi: grouped PBUS inverse (2026-11-30)

Linux ef0d24216ac3ec1dc8a523979364dd87a529a34e; BSP parent f09806353811b2a546ecdfb8ef15ae2dae229791. Continuation of NATIVE-WIFI-PBUS-INVERSE-20261130.md. Default-off experimental esp,phy-pbus-group requires esp,phy-pbus-inverse; selects group instead of single trial.

Four independent nonzero targets in vendor relative order (2,1), (3,1), (2,2), (3,2), then inverse in reverse order. 21 MMIO stores, complete stable double snapshots and active-field-only transient masks, sibling checks, context/grant/deadline guards, quarantine on uncertainty. Peak raw FE+0x898/0x89c = 00000100/04020100, all fields restored. The eight zero-valued vendor commands (including selector5 aliased bank readback) remain unexecuted; no full vendor clear equivalence or RF silence claim. No arbitrary commands.

Group local bound 400 ms, single unchanged 200 ms, individual polls unchanged. First image XIP ac1b2bb83711b28f8f16f05b36d19ef10e61c054992534d2c0ac603585f40820 booted, read PBUS and completed RF-off/BIAS/BBPLL inverse but no group success or pending fault; guard refused. Exact prewrite refusal cause not individually logged in first attempt. Original flash/runtime restored, status 1. Revised fixed group-only lease 1800 ms instead of 1500 ms, no renewal, prior profiles 1000/1500 unchanged; logs preflight/prestore refusal details. Original timing safeguards retained.

Host normal + ASan/UBSan (leak detection disabled): group 93 cases, single 40, RF power 171, readback 5, observation 15, previous models PASS. All 21 store boundaries tested. Runtime fixed group dwell, invalid durations, expiry and overflow, prior lifecycle and independent BBPLL/clock/cal/prepared tests PASS. Strict checkpatch 0/0/0, XIP build PASS. DTB decompiled difference from prior profile solely esp,phy-pbus-group.

Physical Orion s31-runtime-worker-pbus-group-retry-20261130: XIP 4277964 bytes SHA256 ba4e6952fe9b027ef2bc876f713515d24e70ad05d94decf1e26098872aacf1ec; DTB 12394 bytes b03affe668df18c6af4dcad0da7da42d922249e61fb1d36c6537d50e7a05dec3; candidate full 41e94559a3c86c0ca0d6490d09738f51ff8f272163928fc6f004f4fe7900948a. Both harts generation 1/2 exact group success markers peak=00000100/04020100 restored=1, preceding readback all zero, subsequent RF-off and BIAS 77/77, BBPLL four reads each 00c20866. Time from powered PBUS readback log to group marker 120.436/123.761 ms, not pure hardware transaction time. Three runtime expiry serviced 1924/1907/1826 ms. Both-hart/owner/handoff and peripheral regression PASS. Original full flash 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494 restored, original runtime SMP/Ethernet/USB PASS, UART free, FINAL_STATUS=0. Rollback spans DTB 0x300000/0x4000, kernel 0x500000/0x415000, SPL 0x2000.

Private evidence SHA256:
- session 9fe5a5b23d7e57843ed760d8820c70e6f3063ea491de3d02908ecf8fe543dd45
- owner 7813d2c5386d38f0801170b49af32bc3241511ce11d808a9d2b88511d1aff68a
- UART 7862be556b14489143ac7d1fb41b501581a4e9f65f358d9858e1dabbfd4a86a2
- restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c
- restored runtime 3d29d8ec92e0550f65dfca17fa8e3c295fcc39c35fdc41a807b8a90933e68713

Next: REGI2C timing words (three masters) and ownership audit; then BBPLL reg4/ADC/master configuration. Use actual vendor transition/restore evidence, not assumed zero values. No RFPLL lock, MAC or Wi-Fi data path established. No upstream submission.
