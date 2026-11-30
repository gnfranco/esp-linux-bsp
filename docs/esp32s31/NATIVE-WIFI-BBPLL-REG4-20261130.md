# Native Wi-Fi BBPLL register 4 observation — 2026-11-30

Linux 20502d03c35ee758b8f1d9b7a7969c8411e2707d. Follows NATIVE-WIFI-REGI2C-TIMING-20261130.md. Default-off esp,phy-bbpll-reg4-observe requires the qualified SW timing profile. With RF off after BIAS inverse, select BBPLL through master0 (route 0x204, selector 0xff7d), issue two read-only slave 0x66 register 4 commands (0x0466), require exact matching returned bytes, restore via fresh reg8 status commands, verify exact selector/route/context. No BBPLL slave write. Final phase bound 200 ms for this profile alone; original 150 ms otherwise; fixed 2300 ms session unchanged.

First bench refused at master1 reg8 because initial 00c10866 changed to healthy 00c20866. Full flash and Linux restored. Reg8 low calibration nibble is allowed to vary across fresh commands; lock/end and under/overflow conditions remain strict, as does full post-command latch equality to the actual returned word. Added explicit changed/varied healthy results and post-completion corruption cases. 24 reg4 cases and all prior models PASS normal/ASan/UBSan, checkpatch 0/0/0, build no warnings.

Orion s31-runtime-worker-bbpll-reg4-retry-20261130: generation 1 and 2 returned byte 0x63 twice each; subsequent master0 command latch before=00630466 actual=00c20866. Gen1 initial 00c10866 -> both 00c20866, gen2 unchanged. All PBUS/REGI2C/BIAS/BBPLL/handoff/peripheral regressions PASS. Three expiry cycles 2493/2563/2325 ms. Full original 16 MiB flash restored and runtime verified; UART free, FINAL_STATUS=0. 0x63 & 0x0c == 0: vendor target already satisfied in RF-off observation. RF-powered context remains unqualified; do not assume same byte or write BBPLL. Vendor phy_adc_rate_set(1) clears bits3:2 then FE+0x448 bit1 and bit0 set, digital baseline 0x16100000 -> 0x16100003. Next qualify powered read and reversible digital ADC configuration, no analog write if bits already zero. HW timing word +0x2c remains untouched.

SHA256:
- XIP aea6fcd9c265ee38dc7d54f9c318cf36a1db0ae6a87a7362281a0a60214d079b
- DTB 21eef13ba103812ec87e7fdec29768d2c63fb129cf38335c7c5ad2f1e6bb1bcf
- candidate full 47cba5ea82974b1feea7ab43dda457499444a39b9ebb4144e7e59f3ecf09b57d
- session 651649a49fd5cedef646c12ceb04f28d375d8b29c382f012d320e1964add0f8f
- owner 1c19d11a7feb6bdd4337c75663eda2c163d4d172b887e3924695acacd08d2302
- UART ff92087bd3893e75d141136f3a35c9ebb5b64c659dc74d3a8b0858dd55b3a5ae
- restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c
- restored runtime cc3b7377e6ca2f9d8f2078b30b4af0de84c36dbaa1eceb37e542b68132fa37a3
