# Native Wi-Fi REGI2C timing ownership audit

Linux ef0d24216ac3ec1dc8a523979364dd87a529a34e and BSP
b76d13a878ddc16d495c1ce38788be460c2d7e2a. This audit follows
[NATIVE-WIFI-PBUS-GROUP-20261130.md](NATIVE-WIFI-PBUS-GROUP-20261130.md)
and [NATIVE-WIFI-VENDOR-SEQUENCE-20261129.md](NATIVE-WIFI-VENDOR-SEQUENCE-20261129.md).

## Standalone reference

Orion `s31-phy-oracle-regi2c-20261130/bench` completed with status 0.
At analog base 0x2010f800, official `phy_i2c_clk_sel(8)` visits
offsets 0x24, 0x28 and 0x2c in order. At each offset it first replaces
bits 10:6 (mask 0x7c0) with 0x80, then bits 5:0 (mask 0x3f) with 4.
Each full word follows 0x42 → 0x82 → 0x84. The vendor helper with
argument 4 restores 0x42 from 0x84 on all three words, then the official
argument-8 call repeats the forward transition. Applying the same field
order with argument 4 yields the inverse intermediate 0x44. Bit 11 of
0x2c remains clear. The timing trial issues no analog slave writes.

Separate official snapshots recorded ADC 0x16100000 → 0x16100003 and
master configuration 0x2900e408 → 0x2900e448. These are digital register
observations. They establish neither actual BBPLL reg4 data nor Linux
RFPLL behavior. A candidate Linux checkpoint would run after exact
PBUS group restoration, whereas the official combined sequence has its
own PBUS and RF initialization state.

SHA256 digests supplied for the reference:

- ELF `ebbadd2d5698b0b38ba44e2b181899a1b062a18d39a79b90025847a93d75bd70`
- UART `37ea77b2056994e1d98fdc40aeb867650217f396473dc31ef1a632402fb39a69`
- Session `4fa58d9a9031399b802a095355d836ad3db4e23d6d5a93f0a2e059a275235c89`

## Linux write admission blocked

The trusted fixed-image contract excludes other Linux modem and SAR
drivers and external software access. The driver claims the exact
analog and FE apertures and serializes the worker under the bench
mutex. The runtime clock grant checks LP inhibition, PAU reset and
clock gating, and the saved SAR baseline. These checks support a
bounded software reservation.

The locally pinned ESP-IDF register header from fff9895c82d744c7237be8847347bdd1b07c6643
identifies +0x00/+0x04 bit 25 as software master BUSY and +0x08/+0x0c
as software controller configuration and RO status words. +0x10 is
burst control, and +0x14 exposes software burst errors and burst done.
The driver checks both software BUSY flags, both burst errors, and the
qualified full burst status 0x40000001. The same header identifies
+0x24/+0x28 as software timing and +0x2c as hardware-master timing
with arbiter disable at bit 11. The driver's `S31_ANA_OBS_ARB` stores
the full +0x2c word.

The audit found no qualified hardware-master request inhibit or idle
condition for the RF-powered Linux window. The software BUSY flags,
burst status, stable analog snapshots and arbiter-enable readback
cannot exclude a hardware request between a check and a timing store.
The standalone reference verifies the transition in its own context.
The powered Linux PBUS group test verifies FE restoration in a
different context. Neither supplies the missing hardware-master
condition for the proposed Linux store.

A timing write profile remains blocked until there is a verified
condition excluding hardware-master requests for the full forward and
inverse interval while preserving the existing powered context.
The driver, DT profiles and lease durations are unchanged.

## Qualified software-only subset

Linux 39f93a93979887da0b5b198c69f5c51d578b58a5 adds default-off esp,phy-regi2c-sw-timing, requiring the prior PBUS group profile. Only +0x24 and +0x28 are written: 42->82->84 for master 0 then 1; 84->44->42 for master 0 then 1. Eight stores, full stable context checks, no slave transactions during timing changes, +0x2c remains exactly 0x42, pending uncertainty quarantined. Local bound 200 ms, fixed 2300 ms session only for this profile, previous leases unchanged. Guard waits three seconds for expiry. No hardware-master ownership claim.

Host: 107 SW timing cases, 93 PBUS group, 40 single-target, 171 RF power, 15 observation, 5 readback, runtime and BBPLL regression PASS in normal and sanitizer modes. Independent BBPLL model expanded its offset inventory for the new sample indices; 16 grant/drift and 32 expiry boundaries, 12 command and 16 admission faults. Strict kernel checkpatch 0/0/0. Linked guard 122 ROM assignments. Build PASS; merged DTB differs solely by the new property.

Orion s31-runtime-worker-regi2c-20261130: both harts generation 1 and 2 verified stores=8 restored=1 hw=00000042; markers follow exact PBUS group restoration and precede final BBPLL check. Group-to-timing marker intervals 59.104/59.291 ms (not raw bus latency). BIAS 77/77, BBPLL four reads each 00c20866, three session expiry services at 2584/2577/2546 ms, all owner/handoff and peripheral regressions PASS. Candidate full digest verified; original 16 MiB restored, original runtime verified, UART free, FINAL_STATUS=0. No new RFPLL or ADC writes in Linux.

Physical evidence SHA256:
- XIP (4277964 bytes) 4a5ff89c2427a33840433b28a63edac73bbc84775735e02b96e38834620550e8
- DTB (12431 bytes) 94461f309159e22fb8b51a57d13efee209e7b831e7e6d9b00fef6bac9bdf8901
- guard gzip b84b579a8d6f81577e3662bc348112701664f168d445ae372b7612b3c34d43cc
- candidate full 0972b96efc9db7a1d3b380200d6f1c1d0b77268864b25289bf0bc803607dff8a
- session 2821b8cccdab76d9980d6e27e05d488eaa85e2b1820dbd2c251f4a76fe307661
- UART 897c2545faddcc62ea0417143f664321547ce5c6ecba31f940d4803b17bee2a3
- owner 3c97e033e175e6b53fec6537bff20619e5c0ffd434b198261e8ffc6f845e6fe7
- restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c
- restored runtime 51acaf8440a16ae9d10c16a261c417ea43c7b01c325b2614c788a7c8838e0a00

Next: audit FE hardware frequency inhibition and request sources. Pinned ECO0 ROM phy_dis_hw_set_freq sets FE+0x1c bit31 and delays 2 us; phy_wait_freq_set_busy polls FE+0x28 bit8 until set. Existing powered Linux test does not establish that all hardware-master requests are excluded. Do not equate frequency inhibition or sampled idle with exclusive hardware-master ownership. Keep +0x2c unwritten until qualified.
