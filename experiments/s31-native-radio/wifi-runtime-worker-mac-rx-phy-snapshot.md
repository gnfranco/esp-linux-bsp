# D68-A – guarded PHY/clock snapshots during passive RX

D68 is based on physically qualified kernel
`3d2ef946c0510ae9bc0b3e5e5be50aa7abc33f5d` and BSP
`d5be0dfb7b4e8b46201e78f3afc0c98c630d468a`. D67 had zero bounded
DMA/frame evidence despite 3111 external channel-7 reference beacons.

The default-off `esp,phy-mac-on-rx-phy-snapshot-trial` overlay requires
the entire D67 profile. D68 adds observations only; it retains all
D67 RF/FE/MAC/DMA writes, inverse and 200 ms requested hold. It issues
no REGI2C commands, no selector writes, no RFPLL or clock programming,
no tracking calls, no TX or association. Official PHY calibration
itself is not proof of RF silence.

## Provenance and meaning

Local S31 register headers were archived in research
`phy-pmu-sources-05`, `phy-register-sources-03`,
`phy-regi2c-sources-11`, plus the pinned 08e0d30a ESP-IDF oracle ELF/map.
S31-specific names below come from these generated headers; no
cross-target offsets. Relevant SHA256 header identities:

- pmu_reg.h: b1a04a306b9d7ee908e2f7b083d42b7a634f8687b6ee034cfe6f54f385e0d816
- modem_syscon_reg.h: 12dac8bcb6a0db17ce9fcdbd0f11a6a2deb72eba960dca91b588fe8e442c45c5
- modem_lpcon_reg.h: 8b70d89d270234d39bc6e0ae439a7e63a86cecceff10c9d4ebeccefb81e62752
- i2c_ana_mst_reg.h: 5e280fafac6ac82f241d7f2a22f04f06ae539e245d11fe6f9db9620c6ee99808

The S31 reference creates a periodic 1 s tracking timer and may apply
temperature-dependent corrections. Such maintenance is state changing.
The linked frequency-hop completion helper does not establish a lock
indicator. Charge pump DONE describes calibration; frequency completion,
ANA command BUSY and digital PLL power state are distinct. All snapshots
are labelled LOCK_UNKNOWN. No inferred lock bit is used.

## v1 fixed vector

Each record contains one 32-bit raw word per row, in this order;
validity bit i corresponds to index i. PMU CLK_STATE1/2 legitimately
return ffffffff in qualified D67 (both header defaults and physical
baseline). Other all-ones words are treated conservatively as suspect,
not as a bus-fault exception. A readl cannot certify fault recovery.

| Index | Address | Header symbol |
|---:|---|---|
| 0 | 2070401c | PMU_HP_ACTIVE_HP_CK_POWER_REG |
| 1 | 20704184 | PMU_RF_PWC_REG |
| 2 | 207041c8 | PMU_CLK_STATE0_REG |
| 3 | 207041cc | PMU_CLK_STATE1_REG |
| 4 | 207041d0 | PMU_CLK_STATE2_REG |
| 5 | 207041d4 | PMU_CLK_STATE3_REG |
| 6 | 20704208 | PMU_ANA_PERI_PWR_CTRL_REG |
| 7 | 20109c04 | MODEM_SYSCON_CLK_CONF_REG |
| 8 | 20109c0c | MODEM_SYSCON_CLK_CONF_POWER_ST_REG |
| 9 | 20109c14 | MODEM_SYSCON_CLK_CONF1_REG |
| 10 | 2010f018 | MODEM_LPCON_CLK_CONF_REG |
| 11 | 2010f020 | MODEM_LPCON_CLK_CONF_POWER_ST_REG |
| 12 | 2010f800 | I2C_ANA_MST_I2C_CTRL_REG(0) |
| 13 | 2010f804 | I2C_ANA_MST_I2C_CTRL_REG(1) |
| 14 | 2010f818 | I2C_ANA_MST_ANA_CONF0_REG |
| 15 | 2010f81c | I2C_ANA_MST_ANA_CONF1_REG |
| 16 | 2010f820 | I2C_ANA_MST_ANA_CONF2_REG |

PMU CLK_STATE0 bits 26/27 report ANA I2C isolation/retention,
bit 28 BB I2C power, and bits 20–22 modem clock switch/code.
CLK_STATE3 bits [19:16]/[23:20] report PMU PLL power/clock state,
not RF lock. LPCON clock bit 2 is the ANA master gate. ANA_CTRL
bit 25 is controller BUSY; ANA_CONF bits [31:24] are status and
[23:0] are existing configuration. No slave access is introduced.

PRE follows the existing guarded analog-active condition before MAC
sniffer/FE release. POST_RX follows verified enable. POST_WINDOW
follows the unchanged hold and active guard, before MAC disable.
Capture is fixed-size and deferred until after verified disable;
no added logging during the RX observation. Existing owner, lease,
power, clock and deadline guards remain mandatory. PMU is sampled
first; modem/ANA reads require qualified power and the ANA gate.
An unavailable mapping, guard, power or ANA gate yields a partial
mask/reason. No attempt is made to enable anything to get a reading.

The independent validator requires D67 success, three phase records
in order, one generation, valid=1ffff, LOCK_UNKNOWN and bounded
monotonic timestamps. Incomplete snapshots are evidence, not pass.
A physical D68 pass would qualify observation and rollback only;
it does not establish RF lock or a received beacon.

## Verification

Run the independent synthetic parser and extracted D68 window model:
`python3 -B test_validate_d68.py`;
`python3 -B test_d68_snapshot.py /path/to/linux`.
Run the existing full optimized and ASan/UBSan worker regressions
and strict checkpatch. A separate bench trial must keep external
reference traffic on channel 7 (2442 MHz) and verify full 16 MiB
flash restoration before recording physical qualification.

If no lock status exists, D68-C will compare the v1 vector against a
separate ESP-IDF passive channel-7 receiver that demonstrably receives
beacons. That reference is not part of this patch.

## Physical qualification -- 2026-12-06

Kernel a590439de8f98ef2b1bdb1f4ecec67290112f423. RV32 XIP build clean,
strict checkpatch zero findings. Existing 58 model groups passed
optimized and ASan/UBSan (116 markers), new D68 profile gates passed
in quick worker model, eight extracted D68 cases passed optimized
and ASan/UBSan. Synthetic D65-D68 validators passed; host decoder
verified on synthetic and physical captures. DT difference only D68
property. No additional MMIO writes.

All 51 reads valid, three vectors identical. Generation=1 attempt=1:
PRE 98735237687 ns, POST_RX 99050373375 ns, POST_WINDOW 99270072937 ns.
POST_RX to POST_WINDOW 219699562 ns. D65 window requested 200000 us,
elapsed 254392 us. changed_ctrl=0 changed_buffers=0, no-frame-evidence,
disabled_verified=1 analog_restored=1 pinned=1. LOCK_UNKNOWN.
Raw v1 vector across all three phases:

```
5dc00000/ffff0000/91580002/ffffffff/ffffffff/ffff0000/c0000000/10201002/64646400/001be7ff/00000004/66660000/00780369/00200a61/2900e448/0000f7ff/00002004
```

Crystal stable, modem switch enabled/code 2, ANA I2C not isolated or
retained, BB I2C powered; PMU PLL power/clock fields 15/15.
ANA master clock enabled; both controller BUSY fields 0. FE ADC clock
enabled, DAC disabled. This establishes no transition in observed
digital power/clock/controller state, not independent RFPLL lock or
LO frequency. All three raw vectors match. The W510 external monitor
recorded 3006 channel-7 reference beacons with zero kernel drops.
Managed connection preserved; no native frame proven.

An archived (SHA256 verified) 08e0d30a IDF *calibration-only* oracle
has LPCON clock 0x7 vs native 0x4. S31 header defines bit 0 as
CLK_WIFIPWR_EN and bit 1 as CLK_COEX_EN. The IDF calibration also
has HP power word 0x19c00000 vs Linux 0x5dc00000, PMU CLK_STATE3
0x33330000 vs 0xffff0000, and CLK_CONF1 0x003be7ff vs 0x001be7ff
(the latter difference is deliberate DAC-off). These are not matched
operational RX phases; no causal conclusions yet. Do not enable
these fields based only on the calibration comparison. Next D68-C:
collect the identical v1 vector from a demonstrably receiving passive
IDF reference on channel 7, without association/active scan/probe
or deliberate TX, then isolate the first meaningful divergence.
Pinned SDK and PHY version must be recorded; no full IDF installation
currently present on Linvora-dev or W510. The archive has the prior
oracle ELF and a partial reference SDK, not a confirmed sniffer image.

Use `python3 -B decode_d68.py terminal-dmesg.log` to emit decoded JSON.
The W510 test completed FINAL_STATUS=0, original 16 MiB flash digest
verified, restored runtime PASS, UART free; monitor removed. No
external USB storage validation. Evidence archive SHA256
08d85bd6ed6b82106fab1c8751488b2e066f9776f80c10c382f736e119cbe8aa,
all 24 manifest files verified on Linvora-dev under
runtime-worker-phy-snapshot-68/evidence. Package SHA256
e09e0125c2c0ec99c0cb0b820cd7deecad1473fbf8c78b92c60a5326902e4eaa.
Candidate XIP SHA256 93920e7de5c1cc3cdf800ac6bfa80e8d9b418386990c09d915978a00fe2153f1.
Candidate full SHA256 f7ded129107e3fcf4532905db6a35823cd20a76579b2b30669e833711c704ffc.
Original SHA256 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.
