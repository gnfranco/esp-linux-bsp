# Native Wi-Fi: powered PBUS fixed inverse (2026-11-30)

Continuation of NATIVE-WIFI-PBUS-READBACK-20261130.md. Linux ed012dd7e7f94074fbcca27f2c15c14bee1c89ac; BSP parent f227337ecc89b1d45b11b6a1ae96c74f2ec62044. Experimental, default-off, not an upstream submission.

## Contract

esp,phy-pbus-inverse requires the qualified PBUS readback profile. Fixed selector 2 bank 1 only: 0 -> 0x100 -> 0, with nine MMIO stores at FE+0x884/+0x88c. Six exact double-read 14-word stable states agree with the official ECO0 reference. Trigger bit1 explicitly set, BUSY bit31 polled with a 10 ms bound, trigger then explicitly cleared. Only the exact debug status 40800a50 is admitted during the pending verified debug stage. Check context, clocks, power, grant and deadline, including WIFI_BB_CFG twice zero, at store boundaries. No arbitrary target or userspace register access. A partial uncertain transaction quarantines the owner rather than replaying stores. RF-off and BIAS inverse run only after successful PBUS restoration or safe pre-write refusal. No RF silence claim.

The first candidate compiled and passed the host model but the physical guard refused before any PBUS write: at BIAS admission now=51109, deadline=51783, remaining 674 ms, required 740 ms. No new hardware mismatch. Full original flash and runtime restored. The revised profile selects a fixed 1500 ms lease at session start (default 1000 ms otherwise), no renewal, no relaxation of the transaction's 200 ms bound, individual poll limits, or other margins. Runtime validates only these two values. Expiry delivery remains owner-controlled and serialized.

## Validation

Normal and ASan/UBSan worker model: 40 PBUS cases, 171 RF power, 15 RF observe, 5 PBUS readback cases and all prior tests PASS. Leak detection disabled for sandbox limitation; no leaks claim. Runtime model: fixed dwell, invalid durations, expiry and overflow, 28 grant boundaries and 70 journal faults PASS. Clock lease, cal lease, prepared journal and independent BBPLL master models PASS. Strict checkpatch 0 errors/0 warnings/0 checks. Kernel XIP build PASS. Merged DTB exact decompiled difference from previous profile is solely esp,phy-pbus-inverse.

XIP 4273868 bytes SHA256 010e90abdccf5da0f1ff7ef69af93fedfa7f7cd6273f3e8c44feafc471981727. DTB 12363 bytes SHA256 a39e9dfd824142c071ac5619878a7ffff4bba584f77242cbbed02f4e969be760. Full candidate digest 5a35086ef2797d409274791ac58f5e886f83796abeb313b1b48bdbb1b34f9ea0. Original full flash 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.

Orion s31-runtime-worker-pbus-inverse-retry-20261130, Linux 6.18 XIP SMP #78. Both harts generation 1/2: powered baseline latch/status 5ffa0000/00800a50; mode 3ff87fff, six config words identical to vendor and five target words zero. Two distinct kernel "PBUS inverse verified" markers, each between its generation's powered readback and final BBPLL. Driver marker requires all six stable states (including 0x100 then 0) and all nine stores verified with full context; intermediate raw snapshots are not separately logged. Both final dual-master BBPLL reads converge to 00c20866; initial master read in generation 1 was 00c10866, admitted by the existing reference mask. BIAS restored 77/77. RF SDM 005b0063 and RF power-off 00000000. Three runtime/BBPLL cycles, both-hart guard, owner and handoff PASS. Expiry serviced 1607/1624/1516 ms from start, no renewal. Whole candidate digest matched and original flash restored exactly, original Linux reboot and SMP0-1/Ethernet/USB HS PASS, UART free, FINAL_STATUS=0. First attempt retained separately at s31-runtime-worker-pbus-inverse-20261130.

Private evidence SHA256:
- session 79f152d0ac5b2b37a98a7e59c3766d3d2b30e4bb540f991d054cd74e298711d7
- owner dcdaceaed0c8cdaf70237c95fa278e6c524e4f46b015a4b15fb2d9d9ea58dd81
- UART 23af3c62894cc45cc141074ff320cdea88590889c319a2600234644690737a8a
- restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c
- restored runtime 349394f3b312f202900b42154f99d514f6822f0cb7e9eb6c52174b36186b12ba
- first attempt session f678c236f57d0733ccffbd336907f2ddb464bb8f1b3d067c47f8af3f6f93971e

## Next boundary

Expand the already qualified target transaction to the four uniquely mapped nonzero vendor-clear targets (2/3, both banks), in original relative order, verify complete field-word changes and exact inverse. Vendor full clear has eight zero commands and four 0x100 commands; selector 5 banks alias, so do not claim independent restoration or replay that portion without further evidence. A grouped four-target functional checkpoint should precede shared REGI2C timing/ADC and RFPLL. Retain the single-target control profile. No native RFPLL lock, MAC initialization, scan, association, RF transmit or Wi-Fi data-path success yet. The session wall clock is not the physical timing of PBUS; characterize after functional radio bring-up.
