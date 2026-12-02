# ESP32-S31 native post-cap preparation trial

Apply `wifi-runtime-worker-post-cap-prep.dtso` last, after the
[RFPLL cap-transfer stack](wifi-runtime-worker-rfpll-cap-transfer.md).
The default-off property `esp,phy-post-cap-prep-trial` requires cap
transfer and its full chain. The overlay carries forward the TSENS
resource list and appends `phy-command-ram` (0x2010fc00, 0xb4 bytes)
and `phy-fe-update` (0x20100c04, 8 bytes). The driver requires exact
ranges and reserves both under the existing terminal owner before the
lease. No APM, PMP, PMA or PAU configuration changes are needed for
these claims in the local boot stack.

After successful channel 6 programming, cap transfer and analog selector
restoration, the worker stores 45 encoded words in command RAM, then
reads each back before touching the FE update bank. The command bytes
follow `phy_i2c_master_cmd_mem_init` at 0x40011052 in the pinned vendor
ELF (SHA-256 `04a732c4c26947bc38fd5ba48e9d0383f439350add6a3e7c320847cac5bbc496`).
The table uses the measured RC parameters and verified final CHGP byte.
The filter entries for registers 24 and 25 use `params[3] + 2`.
The fill encoding follows the pinned ECO0 ROM (SHA-256
`a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87`).

The FE sequence follows ROM `phy_fe_reg_update` at 0x2f8288a8 and
`phy_dac_scale_set` at 0x2f82873a. It sets bits 25 then 26 at
0x20100c08, checks that FE+0x448 bits 1:0 are already set, then sets
bits 23:16 and 15:8 to 0xff at 0x20100c04. The stores preserve
unrelated bits and the readback verifies the affected fields. PAU
remains clock-gated and in reset with LP handoff disabled. The live
owner, clocks, RF power, idle analog masters and PBUS, and TX/RX and
frequency inhibits are checked throughout. Command RAM is data only in
this trial. No sequencer trigger, TXRF operation, RX/TX enable, or
writes to FE+0x1c, FE+0x28 or LP AON occur in the continuation.

The prior frequency deadline and its 500 ms selector restore window are
retained. The continuation has a 2 s budget and the opt-in lease is 25 s.
`S31_POST_CAP_PREP_RESET_REQUIRED` reports the stage, attempted RAM and
FE stores, verified RAM words, last RAM expected/observed word, and FE
values and masks. Success and failure after admission are terminal.
Reset externally before another trial.

This is exploratory preparation toward a first passive beacon. Conditional
SAR2 setup, XTAL duty, the hardware frequency table and the passive
MAC/RX path remain pending. The profile has no physical qualification.

## Physical result — 2026-12-01/02

Kernel a110c51e2827b16c08a78f56efac74e90b98cc11.
Optimized and ASan/UBSan models pass (64 RC codes, FE ordering,
readback failures and guard loss, prior regressions). Two model
fixture fixes: terminal replay returns -EIO, and reset filter
sequence counters before each table comparison. Strict checkpatch
clean. Incremental XIP build passed. Applied DT adds only opt-in
property and the two exact resource ranges.

XIP SHA256 ddf1d36169ddddde7a8021b9100bca69afbe32a31fba84a0765867d2c520579e
DTB SHA256 5edcdb36295cd0135ecb963167740775d42d6d25986e62aad111d32fb73e3f0c
Full candidate SHA256 19c18815358d3fa808a54d44f1dd1d8cdf82f441c27815a6972e020e9355ca0b.

First physical run stopped before worker admission because the old
host parser expected 12 owner resources instead of 14. Both new
ranges were correctly claimed. Full restore passed. Retest used
identical image and corrected parser, directory
Orion ~/source/build/s31-runtime-worker-post-cap-retry-20261202.
FINAL_STATUS=0, baseline and candidate digests pass, all earlier
PHY stages pass. Cap code 10b, DONE already high. Post-cap marker:
ram_written=45 ram_verified=45 ram_expected=007f016a
ram_observed=007f016a fe_stores=4 latch=0e000000/06000000
adc=16100003/00000003 dac=00ffff00/00ffff00.
Original 16MiB digest restored, Linux runtime verified and UART free.

Evidence SHA256:
- session.log: c9935b4fa2ecb83bf780b8d76e93b26e7d65607b67c9cec4e135342da54cb8cb
- owner.log: f50a1cad734796e118b03783f03e066cc9dcc6374c1bce5c46fb97f4c02a0aac
- terminal-dmesg.log: 69cf20cb4cb6ab713ef4464c8a4b8a14eeed698e88201b5dea7af52f9dce816a
- candidate.uart: 5384845f229982d462e03b6fdcfe2f5c47ebd77fb48b17fa5cefe3e6e4c852f9
- restored.log: 10d9e1eb431a3a168bfd25804f3419f355522cec4f867314b74335935e3b7b6d
- restore-verify.log: 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c

Preparation readback qualified on this board, not actual sequencer
execution, LO lock, RF receive or transmit. Next: SAR2, XTAL duty,
hardware frequency preparation and RX gain/AGC.
