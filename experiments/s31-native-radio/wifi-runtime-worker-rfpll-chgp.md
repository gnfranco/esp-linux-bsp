# Native S31 RFPLL charge-pump trial

Add `wifi-runtime-worker-rfpll-chgp.dtso` on top of the existing worker filter
profile and its prerequisites. The trial is a terminal, reset-required
continuation of the same worker invocation. It starts only after the filter
stage verifies all 18 bytes and returns to the raw-active TSENS context.
The prior physical filter run recorded RC29, 54 commands and endpoint
`route=00002004 selector=0000f7ff ctrl0=002f0669 ctrl1=00090f67`.
The worker verifies the endpoint against the filter values calculated for the
current run. The profile allocates 15 seconds total, including separate 2-second
RC, 4-second filter, and 5-second RFPLL budgets.

## Source evidence

The published kernel base is `b013eca62553becb210571dfbac62d660dd6e741`
and the BSP base is `5ab888edc6c81d7af50c45fefbc0ad5237b93b80`.
The Orion verification identified `phy_rfpll_chgp_cal` at `0x2f825cd4` in
ROM ECO0 (SHA-256
`a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87`)
and `phy_i2c_init1` at `0x2f003248` in the vendor ELF.
The stage 12 and 13 records in
[vendor-phy-oracle-rfpll/reference-stages.txt](vendor-phy-oracle-rfpll/reference-stages.txt)
show init1 then charge-pump calibration, with terminal latch `00730f62`.
[audit-vendor-regi2c-route.py](audit-vendor-regi2c-route.py) decodes slave
`0x62` to master 1 using selector bit 5 and route bit 7 (selector plus two).
The native selector changes from `f7ff` via `ffff` to `ffdf`, preserving
other selector bits. Route bit 7 is clear and the route remains `2004`.

The RFPLL subset saves the initial register 15 byte dynamically and writes
registers 0, 4, 15, 11, 21, and 13 with `68 a8 <saved> 44 08 0a`, reading
each byte back independently. This is intentionally a partial init1
prerequisite. Writes to slaves `0x6b`, `0x63`, `0x66` and the additional
`0x67` init1 writes are deferred pending evidence that they are needed.
The continuation performs no RF TX/RX or frequency programming.

## Reading the result

Look for `S31_RFPLL_CHGP_RESET_REQUIRED`. Its status sequence follows the
baseline read and the register 15 trigger transition. The first poll waits at
least 20 microseconds. A maximum of 32 observations and the phase deadline
bound the poll. Status reads at the same address are separated by a harmless
register 15 read. A high baseline followed directly by high status permits
use of the returned code, with `low_to_high=0` indicating that an independent
fresh conversion was unverified.

`outcome=chgp-complete` records observed bit 7, the lower five-bit code,
the saturated derived setting, the independently read back final byte, and
restoration to selector `f7ff` and route `2004`. This measures charge-pump
completion status and provides no evidence of PLL lock. `outcome=timeout`
records exhaustion of the status poll or the phase deadline. Other guard or
readback failures report `refused`. The logged latches on refusal are the last
tracked values. The worker keeps the existing quarantine and no-replay
behavior, and external reset is required.

## Physical qualification — 2026-12-01

Orion s31-runtime-worker-rfpll-cp-20261201 status0. XIP c310a533dc6dee08c70b046b587c2a422db48d9edfe50fb089ce38b07422090f (4290252 bytes), DTB c3d29e3199975bbdff3ce93221855d1aa6a920ff2d8fd1bc796451c1ad083991 (12917), archive 572b81e1ab6dd3c4fbad345d03e1f9f43f3ea7197e47a9564ab8ae5708dc6bf7, delta f64f7c71e483cc45a6e50b50dae2dc7aad0ae227b34c93b69adbd901d9be56e5, candidate full 1c38aea6a843d3dc5b7e899179e5766251d4c968eac0b607a7ebd83cdba74620. Codex timeout124 after implementation; independent final optimized and ASan/UBSan model 52 cases including all 32 result codes passed (leak detection disabled), prior regressions passed, strict driver checkpatch zero findings, clean build, DT diff only RFPLL opt-in. TSENS raw-active 8/8, raw7d/7e, READY0. RC repeated code29 and params26,9,10,8,22,12, commands30, elapsed1349080us. Filters 18/18 readback, commands54, elapsed1947954us. RFPLL terminal outcome=chgp-complete stage=restore saved=30 init_readback=68a83044080a baseline=89 polls=1 status=89 low_to_high=0 raw=89 done=1 code=9 derived=19 final=73 commands=25 elapsed_us=899982 route=00002004 selector=0000f7ff ctrl0=002f0669 ctrl1=00730f62. Host parser independently verified result and emitted S31_RFPLL_CHGP_PHYSICAL_PASS. Final latch equals vendor stage13. Full original flash digest and restored runtime pass; UART free, wrapper FINAL_STATUS=0. Session SHA 973813da0161b7a0d90cd9015dd3f5597c49e6729651ad39fd2ab3680cc642e6, owner 7440826da1ff8ca2ff4d2a50a9445c1ea4a9b28135741d387b21e502b170fc67, UART 6b1cbd8d9e6f5da1e640e7481a97131e4bbf478ebd0876bcc1da19832a8eb1f2, restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c, restored runtime ca1a71e8784218e8803ac59db0a134dd474e3c1889a4c6587b539b07adc53f8f. Bit7 already high before trigger: functional status/readback accepted but fresh conversion and lock NOT proved. No frequency programming or RX/TX. Next inspect native/reference RFPLL frequency, cap calibration and actual status/lock criteria; determine required omitted init1 and FE/PAU dependencies before a fixed-channel RX trial. Do not equate DONE with lock.
