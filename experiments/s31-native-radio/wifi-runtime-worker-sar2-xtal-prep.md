# ESP32-S31 native SAR2 and passive XTAL preparation

Append `wifi-runtime-worker-sar2-xtal-prep.dtso` to the physically verified
[post-cap stack](wifi-runtime-worker-post-cap-prep.md) at Linux
`a110c51e2827b16c08a78f56efac74e90b98cc11` and BSP
`ee0ed04299dbd677d8fb996681f9ac6ffc9244cb`. The default-off
`esp,phy-sar2-xtal-prep-trial` property requires the post-cap trial and
uses its resource claims. This continuation starts only after command RAM,
FE updates and the post-cap endpoint have passed readback. It adds a 400 ms
phase budget and extends the opt-in dwell to 25.4 s.

SAR2 uses PERIF slave `0x69`, the same slave and master-0 route used by
TSENS. The native selector is `0xf7ff` (bit 11 clear) and the route is
`0x2004` (bit 13 set). Local analog inventory captured controller and AON
state. The later TSENS trial qualified PERIF reg6. SAR2 regs 4 and 3 need
their own hardware observations.

The SAR2 branch follows the pinned vendor ELF
(SHA-256 `04a732c4c26947bc38fd5ba48e9d0383f439350add6a3e7c320847cac5bbc496`)
and ECO0 ROM SAR2 helper. Read reg4. If its low nibble is zero, preserve
the high nibble, set the low nibble to `1400 >> 8` (5), and then write
`0x78` to reg3. Verify each whole byte with a separate fresh read before
proceeding. A nonzero low nibble skips both writes. These checks establish
the programmed bytes and the vendor branch condition.

For the XTAL baseline, deselect PERIF before selecting slave `0x61`
(`0xfeff`, selector bit 8 clear). Route bit 10 is already clear for
master 1. Read full bytes from regs 9, 7 and 10, including the duty code
in reg9 bits 5:0. Restore the TSENS selector under the same guards and
keep the route word unchanged throughout. The trial leaves reg7 bit 5
and the existing trim intact. Duty calibration uses a TX tone and RX/TX
clock and PBUS overrides and is deferred to a controlled RF test.

`S31_SAR2_XTAL_PREP_RESET_REQUIRED` reports the branch, SAR2 bytes, XTAL
sample count and bytes, command count and selector/route. Ownership, power,
clocks, sibling latch, freshness and deadline checks are required. Guard
loss can prevent selector restoration. The existing terminal reset
requirement applies after success or failure, with no replay. RX and TX
stay inhibited and the hardware frequency sequencer remains disabled.

The direct channel-6 SDM and capacitor checkpoint provides the starting
point for the next scoped RX gain/AGC and passive MAC/RX work. The vendor
frequency table still needs calibrated anchors and duty data. On-board
verification of the new SAR2 and XTAL stage and capture of the first
beacon remain pending.

## Physical result — 2026-12-01/02

Independent optimized and ASan/UBSan model passes; strict checkpatch
0 errors, 0 warnings, 0 checks. Incremental XIP build passed; applied
DT adds only the opt-in property.

XIP SHA256 a904d6e627b9ceff05e4befdf74f31c608b87904b5e58347fed30f758de85aa3
DTB SHA256 0b0db9f550e520920502f3a2b82c1db73246aaec8a410c6f28b6d36c08f72ff9
Full candidate SHA256 8be503aecf1fa1e5ccafffb0b7049fb53a3e50b13f52db0ae60734e423650816.

Orion ~/source/build/s31-runtime-worker-sar2-xtal-20261202:
FINAL_STATUS=0, baseline/candidate digests and all prior stages pass.
SAR2 program=1 reg4=60/65 reg3=78, XTAL reads=3 reg9=7f reg7=2f
reg10=20, commands=8 selector=0000f7ff route=00002004.
RFPLL DONE observed without fresh edge; channel6 SDM 313bbb25,
cap code 10b. Command RAM45/45, FE four stores pass. Original flash
restored by full 16 MiB digest; runtime passes and UART free.

Evidence SHA256:
- session.log: 3df0463489effc83dc2049c63c4883bcdf789f1348db5242d7484d0eba3c289c
- owner.log: 01f728f1b1775aeb903a7ab2c78503012196ba8af8d988e560c45b3919d146ce
- terminal-dmesg.log: 244026331812d93fa9c4b1e16a5056f406035f4107b8f15ecc5cc6dd6a6633dc
- candidate.uart: 57fef12a563e2b500ecc89c23e35a81a4ee2982d4a63df8f232426db9340fbf3
- restored.log: 629872cd01a88439114224bacdbc8edf09643d9e0ed1a242c2581cc182c99f20
- restore-verify.log: 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c

SAR2 programmed bytes and passive XTAL baseline qualified on this board.
Not a duty calibration, RF lock or reception qualification. Next scoped
RX gain, AGC and baseband preparation for fixed channel reception.

Tested kernel: 83831f8e857afca7e349d44c0f31c10bff0a0e2d
