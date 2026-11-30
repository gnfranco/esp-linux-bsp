# Vendor sequence audit and reference firmware (build-only)

Baseline Linux f9b21f4c2ad087a41c4ea714855006bc00192e61;
BSP 2590ae54cf89d7dc04a85a3a46bc5ec85b749f05.
Physical control passed on both harts; changed-value trial remains failed.
Follow-up is deliberately offline; no new board writes, no altered guard.

## Source and clock contract

Pinned local Espressif SDK sources correspond to IDF 08e0d30a74ad0bfd5a34933142b80f45619ee410.
Relevant official paths:
- components/esp_hal_regi2c/esp32s31/include/hal/regi2c_ctrl_ll.h:
  clock enable and check use MODEM_LPCON.clk_conf.clk_i2c_mst_en.
- components/soc/esp32s31/include/modem/modem_lpcon_reg.h:
  MODEM_LPCON_CLK_CONF_REG = base + 0x18; CLK_I2C_MST_EN = BIT(2).
  Modem LPCON base 0x2010f000. Force-on register is distinct at +0x1c.
- modem_syscon_reg.h: CLK_CONF +0x04 bit12 selects 160 MHz for I2C.
- components/esp_phy/esp32s31/include/phy_init_deps.h:
  PHY_INIT_MODEM_CLOCK_REQUIRED_BITS = 0x0038e5ff.
- components/esp_hw_support/periph_ctrl.c and modem/modem_clock.c:
  phy_module_has_clock_bits tests mask via PERIPH_PHY_MODULE, which reads
  MODEM_SYSCON CLK_CONF1 (+0x14).
- components/esp_hal_regi2c/esp32s31/regi2c_impl.c:
  route via CONF2 and slave selector, poll BUSY before and after each
  command; no explicit write delay in this HAL. This is not proof that
  ROM phy_i2c_writeReg has exactly the same implementation.

Linux drivers/soc/esp32s31-wifi-irq.c s31_prepared_check_hw already
checks LPCON+0x18 == 4 (line 1084), including the exact root gate.
s31_prepared_verify requires S31_CAL_CLK1_BASE=0x0038e5ff plus
BT BB/APB bits, and S31_CAL_CLK0_BASE=0x00201002 plus SEC_APB;
the base includes the 160MHz I2C selector. The last physical control
logged lp_clk=0x4. Root gate and vendor required clock mask are thus
already represented by the checked contract. Missing root gate is
not the leading hypothesis given these observations. No duplicate gate
write or extra observation needed; do not infer actual electrical state
from digital readback alone.

## Static vendor sequence

Linux experiment libphy.a SHA256
116c7c3a55e2ddfd7937edad2667b5d64717f1967519a0201ca6354246f0b1a2.
New vendor-sequence-manifest.py extracts ordered R_RISCV_CALL sites for
register_chipv7_phy, phy_rf_init, phy_bias_reg_set, phy_open_i2c_xpd_new.
Real archive verification PASS: 22/26/2/2 sites; 52 total.
Private manifest SHA256
8699d3205ed8daf57ad11632fff105d9520fed4a63f157a0300e5d812987f9c5.
Location: linvora-dev deps/s31-research/wifi-first-20261127/vendor-sequence-audit-01.
Static sites are not a dynamic trace; branches may skip sites.

Observed first-init path: register_chipv7_phy -> force TX/RX off,
frequency reset/disable, I2C master reset, parameters/XTAL/version,
phy_rf_init, phy_bb_init. RF prefix call sites in phy_rf_init:
0x06 phy_open_fe_bb_clk
0x10 phy_bbpll_cal (argument 1; ECO0 ROM body captured earlier sets
BBPLL mode at 0x2010f818; not proof of completed calibration)
0x1a phy_bias_reg_set
0x24 phy_open_i2c_xpd_new
0x2e ets_delay_us (10us)
then PBUS clear, I2C clock select, BBPLL set, ADC rate, I2C master
register init, power detector, FE, temperature/RC and RFPLL routines.

phy_bias_reg_set has two calls to ROM phy_i2c_writeReg, first slave
0x6a, host=1, reg0, value 0xaf, then reg1=0x7f. No explicit delay
between them in this function. Actual ROM write routine behavior and
analog bit semantics still unknown. A single reg1 modification is not
the vendor sequence. phy_open_i2c_xpd_new touches PMU+0x184 and
+0xf0 and contains a 100us delay, then accesses PMU+0x208; this is
a later step, not an instruction to write these registers on Linux.
Earlier ECO0 ROM open_fe_bb_clk writes PMU+0x1c OR 0x0040000f;
SDK PMU_HP_ACTIVE_HP_CK_POWER_REG defines XPD_BB_I2C bit22,
low nibble reserved. Current 0x5dc00000 has bit22 set, low nibble
unqualified. Do not replay reserved bits without a contract.

## Official ESP-IDF reference build

Project: experiments/s31-native-radio/vendor-phy-oracle.
Reused existing SDK and compiler on Orion (no duplicate large install
on linvora-dev, ~3 GB free). SDK 08e0d30a, actual SDK libphy.a hash
37a56eb83a54cf4378c121ff131befbc10a4490347ffe36317d66d95483578e7,
different from Linux archive. Linked reference bias function nevertheless
has identical two observed values/order and the same ROM call address
0x2f8012f4. Compare versions explicitly before extrapolating.
Built target esp32s31 with --preview. Official configuration selects
esp_phy_enable -> esp_phy_load_cal_and_init -> register_chipv7_phy.
Second build disables calibration NVS storage, selects full calibration
by SDK code path, no scan/association. Link disassembly confirms
both entry and bias wrappers call the actual vendor routines, and
esp_phy_load_cal_and_init calls the wrapped entry, phy_rf_init calls
the wrapped bias function. No load/store cal-data NVS calls in entry
path. Four snapshots include timestamps, LP/SYS gates, PMU words,
and gated controller/FE observations. Wrapper reads may perturb timing.
No claim of RF silence, slave readback, or physical calibration yet.

Build status 0, ORACLE_LINK_AND_CONFIG_PASS. App 208192 bytes.
Binary SHA256 9dc89267b03b5f5b076a94ca86881fca63c1240df5d16df9881d5e006f4fde3d.
ELF SHA256 e5a914c0fd39e00f9d56407726a24463b6178cb95807af31dccf904f246f4349.
Bootloader SHA256 a24c8e81f85d9890a6d5031005312eecb8abba2c8b15943fb69f48aff7a74964.
Partition table SHA256 7f00b6c042a89b15b0cac534f82ed988caf29278ff5700b0c511eb1b5bb7c820.
Private artifacts Orion ~/source/build/s31-phy-oracle-20261129.
Sources hashes identical across hosts. No flash or hardware calibration
executed; stable Linux image retained, UART free.

## Next gate

Before a single reference hardware run, prepare backup and verify rollback
for ALL firmware regions (IDF writes 0x2000, 0x8000, 0x10000; previous
Linux two-span rollback is insufficient), or use a separate equivalent
board. Capture four snapshots and compare PMU/clocks before vendor bias,
after both vendor stores, and after full calibration. If version difference
could matter, reproduce with matching supported SDK/library before drawing
conclusions. Consider ROM write routine body and vendor context before
another changed-value Linux trial. Keep PAU/LP/SAR ownership and existing
RF guard intact; no PMU reserved write or M-mode broker implementation yet.

## Full backup and offline failure triage

Orion bench/full-backup.bin contains exactly 16777216 bytes; SHA256
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.
Read-only backup completed; independent esptool full flash digest matched.
All five stable Linux payloads match byte for byte within the dump.
Post-backup Linux boot and both harts, Ethernet, USB presence and UART
release verified. Backup retained privately on Orion, not committed.
The remote tool refused the proposed reference flash/recovery harness;
no candidate flash or PHY calibration was executed. Do not treat backup
verification as a demonstrated full recovery write.

Reviewed the exact failed source at Linux 3277b02dc8b3, not just the
subsequent diagnostic code. At least one changed-value store was attempted,
but the archived log has neither the explicit command timeout/echo failure
nor the explicit BIAS data mismatch message. The attempted-state flag
remains set until all verification completes, so its fault message alone
cannot distinguish whether the inverse had already been issued. The old
code had silent EIO branches in the per-step full resource/deadline checks,
BBPLL selector transitions, final BBPLL result/latch comparison and last
selector/latch check. Failure interval from BIAS_TEST marker: 199.531 ms;
control intervals: 211.942 and 210.761 ms. These times are compatible with
a late check refusal but cannot determine the failed command. Prioritize
the final BBPLL/latch and resource checks as hypotheses, not established
causes; do not conclude that BIAS1 failed to latch or failed to reverse.

The archived ROM snapshots for RF prefix, frequency and shutdown do not
contain a captured phy_i2c_writeReg entry/body. The symbol map identifies
0x2f8012f4 but the actual ROM implementation remains unverified.
The official SDK reference snapshots are still required to establish
vendor PMU/clock context. No guard relaxation or changed-value trial.

## First physical vendor reference trial

The original harness creation call succeeded on unchanged retry. No
security configuration modified. Orion bench scripts passed syntax;
all five baseline slots plus both exact previous rollback spans matched
full backup. Three reference flash images passed verification. Official
ESP-IDF 08e0d30a booted both cores; phy_version reported
100,dd4c590,Jul 14 2026,10:33:03. After S31_ORACLE_BEGIN and the
PHY version line the chip reset: HP_SYS_HP_WDT1_RESET, Core0 saved PC
0x2f827466, Core1 saved PC 0x400023ce. Second initialization observed;
capture aborted. No completed snapshots. Cause unknown; neither vendor
library nor wrappers nor prerequisite setup can yet be excluded.
Next: symbolize Core1 PC against exact ELF, locate Core0 ROM PC from
qualified ROM mapping, compare uninstrumented official Wi-Fi init and
instrumented reference. No disabling watchdog or blind BIAS retry.
Candidate rc=1. Prefix restored, entire 16 MiB flash digest verified
against full-backup.bin; stable Linux SMP/eth0 and USB boot confirmed,
kernel log screen zero matches, UART free. FINAL_STATUS=1 describes
candidate failure, not recovery. Evidence private on Orion under
s31-phy-oracle-20261129/bench. oracle.uart SHA256
c177ab7f760f16a07ffa56089b20433ce2df9793ee3e98bcb04d99a381ad67fa;
session.log SHA256
7b4b4099f9f3fff1a3faebf2c2552e4b338dfa8c9efd46748525a841a3914f8e;
restored.log SHA256
df0dd3a990aa75d79cdc99922a9ffe7ea8a42e53b117588b4cc4f55e201b9bcb.

## Public Wi-Fi API reference: first successful official calibration

ROM ELF from installed esp-rom-elfs/20260528, ESP32-S31 rev0:
SHA256 a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87.
Core0 saved PC 0x2f827466 symbolizes to phy_disable_agc, which accesses
FE+0x30 (0x20107030); Core1 0x400023ce resolves to panic_handler.c:179
in the exact failing app ELF. Not proof of a stalled bus instruction.
Public esp_wifi_init calls esp_wifi_power_domain_on before internal init.
Unlike the earlier direct esp_phy_enable call, official init/start/stop/
deinit passed physically with both wrappers and the watchdog enabled.
No scan or association invoked, Wi-Fi and calibration NVS disabled.
Calibration return=0, mode=2, calls=1, bias_calls=2. First pair of bias
snapshots was overwritten by a second call after calibration returned;
the old strict validator rejected that count. This is a capture-design
failure, not an observed PHY failure. Do not equate this with Linux Wi-Fi.
Entry: us=164146 lp=7 clk0=10201002 clk1=003be7ff pmu1c=19c00000
pmu208=c0000000 ctrl1=01070561 conf1=00fffeff conf2=4.
Return: us=226992 pmu208=c0000000 ctrl1=005b0063 conf1=00ffffef
conf2=0003fa04. Later bias pair us=368893..368913, pmu208=80000000,
ctrl1 0177016a -> 017f016a, conf1=00fffff7 conf2=0003fa04. This is
command latch, not independent slave readback. Need retain first pair.
ROM phy_i2c_writeReg entry 0x2f8012f4 -> 0x2f82a378 -> body 0x2f82a30e;
body ORs 0x05000000 rather than SDK HAL/experimental Linux 0x01000000.
Bit26 undocumented in SDK CTRL register, poll BUSY bit25; callbacks
provide lock, routing, unlock. Do not replay reserved bit based on this.
Full 16 MiB rollback digest PASS, stable Linux both harts/eth0, UART free.
App 782016 bytes SHA256 811012d58f130110b2c1ab2965b3fd99fb9a7e591cc81c6062e280e87e4c09e6.
ELF SHA256 9c10101079f3a76e9c54fa50fd09ad796f37ab6e8a10ee0036c0e97a7c49c6a3.
Private logs Orion s31-phy-oracle-wifi-20261129/bench; UART SHA256
dd3b8ecbf6cc91fed704dad4f838205b61a1ad2b5f166256e7933f55faa1ca6c.
Session SHA256 553c5d9638de7bdb60e7adc4fa2bceae1344b15b883564eb00416a1d7fa0cdbb.
Next: bounded multi-call trace, distinguish call inside register_chipv7_phy
from later calls, compare first calibrated values and route/selector to Linux.

## Qualified multi-call reference

App 782224 bytes, SHA256 06105e0272e13d3a365673252254689895466bfd5190a1b427b553e42a432d40.
ELF SHA256 86e6d9085d08c23cac1a058efd078a35d7ff5c9fdc384790be58957ffdcca6ef.
Bounded trace preserves up to four BIAS pairs; two expected and observed.
Official API init/start/stop/deinit PASS, calibration mode=2, result=0,
validator six snapshots PASS, watchdog enabled. Caller 0x40010602
symbolizes to phy_rf_init; caller 0x2f003826 to phy_wakeup_init.
First bias 164193..164206 us (13 us), within calibration 164112..225405
us (61.293 ms). Second bias 367298..367318 us (20 us), outside calibration.
All six snapshots LP=7 CLK0=10201002 CLK1=003be7ff PMU1C=19c00000.
First pair PMU208=c0000000, CTRL0=00000000, CTRL1=01070561 -> 017f016a,
CONF1=00fffeff, CONF2=00000004 -> 0003fa04, FE400=04188100,
FE800=0f07a2d8. Return PMU208=c0000000, CTRL0=012f0669,
CTRL1=005b0063 CONF1=00ffffef CONF2=0003fa04 FE400=0418e100.
Second pair PMU208=80000000 CTRL0=012f0669 CTRL1=0177016a -> 017f016a,
CONF1=00fffff7 CONF2=0003fa04 FE400=0418e100 FE800=0f07a2d8.
Compare to Linux qualified analog grant PMU208=40000000, PMU1C=5dc00000,
selector=0x2d/0xffbd and route=4. Do not copy entire vendor register words:
other clients, clocks and PMU state differ. Next audit documented power
fields and vendor routing callback; preserve SAR/LP/PAU/SMP ownership.
Both bias results are command latches, not independent slave readback.
No Linux RF calibration/scan yet. Full flash 16MiB digest PASS; restored
Linux both harts, eth0, USB, kernel log clean and UART free, FINAL_STATUS=0.
Evidence private Orion s31-phy-oracle-wifi-multi-20261129/bench.
UART SHA256 7dbee1ca3349b31712777baf2ff8c5b321a33bce26d265b6c6cce27367f2a949.
Session SHA256 82777e7ab89b00d4c329c4ffa55602f0181301c9651d43ecb978061c637a2701.
Restored log SHA256 5f693e2eea6b52c047a9e3d2d90f58b628420bb7dfaa85bb3e1ef2b3fd0dcab5.

## SPL peripheral REGI2C reset-release experiment

U-Boot base 7c053400864fbe0e8479a5ab6cebfa57441e906c;
experimental commit 02feb59eb16673a8c4b811bdb9f10b21b63be0ec,
branch experiment/s31-spl-perif-regi2c. Default-off Kconfig option
S31_SPL_PERIF_REGI2C_RELEASE. At the end of spl_board_init, after
existing PSRAM and clock setup, accept PMU+0x208 only at 0x40000000
or 0xc0000000; set bit31 only when held reset and already powered.
Never assert reset, change PLLs, write analog slaves, or touch RF.
Unexpected value skips operation; exact readback logged. This is a
limited boot-time experiment, not full SDK pmu_init or SAR qualification.
Build PASS using original GCC 14.1.1 toolchain/config plus opt-in.
SPL image 39232 bytes SHA256
846aa459efe2a33e9f4e4a09b0a986f8c57739def0f2334dae1286155a2466d4.
ROM header DIO/80MHz/16MiB, entry 0x2f040000, checksum/hash valid.
First preflight failed on relative backup path before any flash write;
corrected absolute path, verified baseline and candidate whole flash.
Only 0x2000..0xbfff (40 KiB) modified, original remainder preserved.
Physical marker S31-PERIF-REGI2C PASS before=40000000 after=c0000000.
Stable Linux boot with both harts, CramFS ro, eth0, USB media and DMA
alignment markers PASS. No RF calibration or Linux driver modifications.
Rollback original SPL span and full 16 MiB digest PASS; runtime PASS,
UART_FREE, FINAL_STATUS=0. One boot, no exhaustive peripheral regression.
Private evidence Orion s31-spl-perif-regi2c-20261129/bench:
session SHA256 a545d97f0f33f096c6d7b502d3df694109e4c4a391fbe790eb98bbec4ef4886e;
candidate UART SHA256 94d3d64b217637cad0c8647b27ea0bb31b780f06acb7c34719d71a856a735e28;
restored UART SHA256 fda9a7bc60f5dd81509a4b1af781ad21219fae2ebf651d089b01d15c77d20961.
Next gate: observe PMU+0x208 during Linux boot and prepared grant with
experimental SPL. Existing strict 0x40000000 predicates must not be
silently weakened; use isolated profile with exact expected handoff,
verify SAR/LP/PAU invariants and run read-only BIAS control first.

## Combined SPL and Linux read-only BIAS experiment

Linux 0e3a05df519b5a0d6ea8f232880aec95e23d4d4c, BSP
b753e7c524d1e1176ad7ba073852d2808492f68f, SPL 02feb59eb16673a8.
Default-off esp,phy-bias-rel requires exact PMU+0x208=0xc0000000;
mutually exclusive with old BIAS properties, no BIAS slave writes.
Existing analog sample/BBPLL/FE clock predicates use exact profile value;
new profile additionally checks prepared journal, runtime grant before
and after SAR checks, and boot admission. Legacy 0x40000000 retained.
This is not a general read-only profile: qualified FE/BB prefix and
selector/CTRL read commands still write their existing control registers.
Worker and BBPLL model tests PASS normal and ASan/UBSan, including wrong
PMU state, mid-command drift, and disabled BIAS write ioctls; analog
predicate 24 negative conditions PASS. BBPLL test extraction repaired
for current function boundaries. Strict checkpatch 0/0/0. Kernel XIP
4265676 bytes, SHA256 f5e333100e792db431e4c90fad7ec99f7a840a270cd69437e0275ba37c5206ff.
DTB 12271 bytes, SHA256 bbd25cfb1bdfa81b76cb77c48c6265197b370b8839e9c1cbe4a1453f9c5fd8c3.
Guard gzip byte-identical to prior read profile, 122 ROM assignments,
RF_EXECUTION_ALLOWED=false. Transport hash verified both hosts.

One physical cycle with exact three flash spans 0x2000/0xa000,
0x300000/0x3000, 0x500000/0x412000; baseline and candidate whole flash
verified. SPL PMU transition 40000000->c0000000 PASS. Linux probe
expected=c0000000 actual=c0000000 and IDLE samples agree. Both harts
BIAS0=77 BIAS1=77 BBPLL CTRL1=00c10866, same as previous profile.
Clock vector 00000187/00000005/5dc00000/2100e408/c0000000; only last
word differs from previous qualified vector. Three dwells 1104,1109,
1014 ms; cumulative SAR checks 3113,6159,6500. BBPLL six reads, owner
claims, restricted access, handoff, PM veto, clean detach PASS; no RF.
SPL_AND_LINUX_BIAS_RELEASE_PASS. Exact three-span restore and entire
16 MiB digest PASS; original Linux SMP/eth0/USB and clean kernel log,
UART_FREE, FINAL_STATUS=0. No exhaustive peripheral regression.
Private evidence Orion s31-runtime-worker-bias-released-20261129:
session 28b375939e22d35054c2176f57b0dce9cc448de0f40bdf8110996734d8ea30a1;
candidate UART 0831c0b2a315ee21b53e7164e779295e9b86d744038fec02916aff63d705429d;
owner log d89a83caa2bdcf1420c6dd427be4690411de5792591d4b2f9862eee5a698e711;
restored UART b722cd8498158e7ea527ad7a92a106036a8f53e5361fdc34c76b9f15fae4688d.
U-Boot personal push not confirmed (GitHub commit query returned 422);
byte-exact format-patch preserved separately in BSP experimental directory,
SHA256 2b5a63550e5f991a52e85218e97e214d1a2871c0a990f8159b726a88cca4fab1.
Apply only to U-Boot base 7c053400, not automatically to Linux patches.
Next: compare vendor route/callback and command semantics, especially
ROM bit26 and first bias pair, before enabling changed-value writes.
The PMU release alone did not change readback; causation of prior
changed-value failure remains unresolved. Do not copy reserved bits.

## ROM REGI2C routing audit and storage discipline

Exact qualified ESP-IDF reference ELF (86e6d908...cca6ef) examined on
Orion using installed SDK tools; no new SDK copy, build, or flash.
ROM read path 0x2f82a032 -> 0x2f829ffa obtains read-mask and host via
callbacks, writes inverse read-mask to CONF1, issues command with bit26
set, polls BUSY bit25, extracts returned data. ROM write at 0x2f82a30e
uses lock and host callback, not the read-mask callback; ORs 0x05000000
(bits 24 and 26). Bit26 is common to ROM reads and writes, not a
write-only flag. SDK header documents bits24:0 and BUSY bit25 only.
Official HAL does explicit slave selection for both reads and writes
without bit26; its CONF1 mask covers 24 bits. No proof of bit26 semantics,
so no replay in Linux. Physical reference first BIAS pair leaves
CONF1=00fffeff, CTRL1=017f016a, CONF2 changes 00000004->0003fa04;
bit26 is absent in post-command latch, not proof it had no effect.

Decoded 14 slaves from exact ELF host/mask tables and cross-checked
all against SDK HAL bit positions. Host 1: BB, TXRF, SDM, RFPLL,
BIAS, ULP. Host 0: BBPLL, SAR_MASTER, SAR_SLAVE, PERIF, APLL,
CPLL, MPLL, DIG_REG. Vendor callback computes
CONF2=(old & 0xfffc000f)|0x0003fa00, so the route bits 17:4
are changed together. Linux route=4 sends BIAS and BBPLL to master1.
BIAS mask=0x40 (CONF1 selector 0xffffbf for full 24-bit SDK mask),
BBPLL mask=0x80 (selector 0xffff7f). Existing Linux qualified selectors
0xffbd and 0xff7d deliberately preserve original low bits and do not
copy entire vendor word. Important: wholesale CONF2 copy would reroute
SAR and MPLL/PSRAM-related slaves as well as BBPLL, so it is not an
appropriate isolated test. Next discriminate vendor read/write command
behavior with official reference and documented HAL, then evaluate
isolated BBPLL route only under existing ownership and exact restoration
contract. No physical change, RF, or changed-value BIAS trial in this
audit. New audit-vendor-regi2c-route.py provides offline ELF decoding
and negative tests; original ELF remains on Orion.

Disk: shared linvora-dev backing filesystem 38G/33G, initial 3.0G
available (92%). Four inactive Kbuild output trees session-build,
native-wifi-f-only-build, irq-mask-kbuild-02, alignment-control-build:
removed only generated .o/.o.cmd/.a.cmd (4 x 2897 files,
about 449 MiB allocated). Verified .config, linked vmlinux, System.map,
and xipImage hashes unchanged for each tree; source and evidence
retained. Available space after cleanup 3.5G (91%). Active build
wifi-reserve-kbuild-01 remains 140M. Reuse this build, keep reference
firmware/ROM on Orion, avoid duplicated SDK/toolchain/full flash dumps
on linvora-dev. Review disk before building; do not clean unrelated
service data or browser cache.

## Isolated BBPLL master comparison candidate

Linux a24f25929eec40cff2a81c0f39999ec8c53d195e.
New default-off esp,phy-bb-m0 profile requires the released peripheral
REGI2C PMU state and the restricted hold/analog owner; excludes runtime
FE and worker operations. Compare two fixed BBPLL reg8 reads through
master1 then master0 within a single grant. Only CONF2 bit9 changes
(route 4->204->4); select BBPLL with prior qualified 0xff7d, restore
selector 0x2d before switching or restoring route. Never reroute SAR
or MPLL. No slave store, reserved bit26, vendor call or RF calibration.
Track CTRL0 and CTRL1 read-result latches exactly across generations;
do not replay a command latch to restore it. Require matching results,
exact stable configuration, live grant and deadline checks; quarantine
on uncertainty, with route attempted marker until restoration verified.
Master0 timing/status predicate is deliberately strict until observed.

Actual extracted-function model passes normal and ASan/UBSan: three
cycles, 16 grant/drift boundaries (each tested separately), 32 expiry
boundaries, 12 command faults and 13 admission faults. Legacy BBPLL
and worker models pass. Strict checkpatch 0/0/0 after alignment fix.
XIP build PASS, 4265676 bytes, SHA256
f13f7e36dd20e5d5432162c3554c401e6b985715074ecf1f4492fbfb42a1d824.
DTB 12017 bytes, SHA256
fd18fdb0fc0c90b99f5d91a90828cda01d40e2059bc7eab7a3fe6f5569965b7a.
DTB decoded: owner/hold/BBPLL comparison enabled; no worker profile.
Reused wifi-reserve-kbuild-01, no new SDK/toolchain/build tree.
Candidate build retained in runtime-bbpll-master-compare-01; disk 3.5G
available. No physical test or flash write yet. Next use existing SPL
and exact three-span recovery harness, with a hold-only test rather
than worker application. Compare master0/master1 results and verify
route/selector, lease expiry and full flash restoration.

## First physical dual-master attempt and diagnostics

Diagnostic Linux 2426d2e2be69a2374b9b8bde736134742793a830.
First candidate a24f25929eec: baseline and candidate whole-flash digest
PASS, released PMU admission and initial owner checks PASS. First hold
failed with -EIO, phase=3, generation=1, attempted=verified=18.
At 17.534849 s BBPLL route attempted; restoration unverified; owner
pinned. Control flow proves initial master1 reads passed but does not
identify whether master0 route/selector/sample/result failed. No claim
that the route write itself succeeded. Three cycles not completed.
Exact three-span rollback and whole 16 MiB digest PASS; original SMP,
eth0, USB, kernel log clean, UART_FREE, FINAL_STATUS=1 (candidate).
Private Orion evidence s31-runtime-bbpll-master-compare-20261129:
session f678c236f57d0733ccffbd336907f2ddb464bb8f1b3d067c47f8af3f6f93971e;
UART 44a8d4a4dd6e701c1235e5752b61f205fc20d849078d6479907aca91464fe4ce;
owner 81179baa2a51704f7310befa1e69f2a452b26b73278d108350e459cc46749a27;
restored 90952abc7e8cb30091c3cec209c25abf6a74d719d324e0619e84e8a738945301.
Diagnostic adds failure-only messages with first mismatched index,
expected/live values, expected route/selector, deadline/grant/sample
refusal and invalid command completion. No new MMIO or relaxed predicate.
Extracted model normal and ASan/UBSan PASS, strict checkpatch 0/0/0,
XIP build PASS SHA256 cb0eaf4e4427116c91a02e0cc7bcc616b4f05b8c1ac013fb229c3e2cabe2cdbb.
Same SPL/DTB, verified delta reconstructed on Orion. Disk 3.4G free.

## Physical diagnosis of BBPLL selector status

Linux c3b9608a7be17bfe8c184c7d85b99bb185d47b64.
Diagnostic candidate 2426d2e2be69 failed in generation 1 before the
first master0 command. Physical log at 17.467888 s:
modem-bbpll-compare mismatch index=4 got=07000000 expected=06000000 route=00000204 cfg=0000ff7d.
Index 4 is TIMING1 (+0x0c, I2C1_CONF); SDK defines bits31:24
I2C_ANA_MST_I2C1_STATUS as RO and bits23:0 as R/W.
Previously qualified bit24 changes on selection through master1;
observed same bit on master0 route before command. Exact reason for
status bit assertion is not documented. No other mismatch observed.
No master0 slave read was issued. Route restoration unverified,
owner pinned. Full flash rollback digest PASS, stable Linux SMP/eth0/USB,
UART free, clean kernel log. FINAL_STATUS=1 describes candidate failure.
Private Orion s31-runtime-bbpll-master-diagnostics-20261129:
candidate UART 64d8498135f366a9f6ed1c042686b56eb60a471a357be96e4f28c724ce90e4a3;
owner log e3f2a911200504fe2a6912c42e9f868bbfcf6c12ae543b9451b8489523881954;
restored log e0a94be5b23b4a1b10b0c30f4663021713473c9686c9756165acd43652b79a8f.
Extend existing bit24-only normalization to exact BBPLL selector
0xff7d with exact route 0x204 as well as route 4. All other bits,
configuration, grant, idle-state, deadline and latch checks unchanged.
Model now reproduces observed selector status on both routes.
496 independent non-exempt timing bit fault injections (31 x 16)
and idle bit24 refusal PASS, normal and ASan/UBSan. Prior compare
fault suite PASS; strict checkpatch 0/0/0. Kernel XIP build PASS,
4265676 bytes, SHA256 e45c9d303625a287fede9ea90f94677d954cfe22183307764ba335267eff2fd3.
No new RF operations or slave stores. Physical correction not yet tested.
Reuse active Kbuild, 3.4G available.

## Physical qualification: isolated BBPLL comparison on both masters

Linux c3b9608a7be17bfe8c184c7d85b99bb185d47b64, BSP 3107cbb6048f.
Selector-dependent RO TIMING1 bit24 correction physically PASS.
SPL PMU transition 40000000->c0000000 and exact Linux admission PASS.
Three generations, each with two fixed reads per master; all 12
commands completed and both master results matched 00c10866.
Physical comparison log times 17.506838, 19.978873, 22.452212 s.
Every comparison restored route=00000004 and cfg=0000002d.
Dwell 1009,1033,1024 ms; cumulative SAR checks 581,1101,1621.
Owner claims, PM veto, restricted access, handoff and clean detach PASS.
No BIAS slave writes, RF calibration, scan or worker integration.
PREPARED_OWNER_BENCH_RC=0; SPL_AND_LINUX_BBPLL_COMPARE_PASS.
Original three-span rollback and whole 16 MiB flash digest PASS.
Original runtime probe returned status 97 solely because it expected
Kingston DataTraveler; restored boot actually enumerated USB DISK 2.0,
30322688 sectors. First follow-up reopened UART (automatic reset)
and probed before USB block enumeration completed. Second independent
probe retained kernel/DMA/SMP checks, allowed 8 s settling, verified
high-speed enumeration, block device /dev/sda, size and speed=480,
eth0, both harts, and CramFS RO. RESTORED_RUNTIME_PASS, exit 0.
Original status/logs retained unchanged; recovery qualified by separate
follow-up, not a rewritten FINAL_STATUS. No additional flash writes.
Private Orion s31-runtime-bbpll-master-selector-20261130:
session 6ad3b3c62795a27d616a9ae2d931006ef494a3c41618e01a78339389db9ab2b9;
candidate UART f6fefe14c82a68ea699ea9bc891f8013e658a5154f6e6b5b210d1be1559339bf;
owner dce7e36fa3db0bad09d7c931ab98cb55ca4b9bfe86a3aac7e088de9a48408d51;
original restored log 7c90b6cce951b11a32cd07112c0b8053d8d1768801990b8ba87c6bb90089e38a;
restore-followup-2/runtime.log d238a0927bf5aaf5fe604ac6269cdbbbd1552f450ea14201003e1bc9f52678e9.
Next gate: integrate qualified master0 read-result latch and exact
route/selector verification into a separate read-only BIAS worker
profile, preserving the legacy profiles. Existing BIAS worker
requires CTRL0=0, so cannot simply combine DT flags. No general
vendor routing copy or undocumented bit26, no changed-value BIAS
trial until the combined read-only profile is qualified.
Disk 3.4G available; reused active Kbuild and transferred only delta.

## Combined dual-master BBPLL and read-only BIAS candidate

Linux b4d2acb853810662a81e7de00a7911639d2420b1.
Separate default-off esp,phy-bias-m0 requires released PMU state and
the existing clock-pair worker prerequisites. Reject combination with
standalone BBPLL comparison or any other BIAS profile. At hold start
reuse qualified dual-master BBPLL comparison, restoring route 4 and
selector 0x2d. BIAS uses the already qualified master1 read sequence.
Require both recorded BBPLL latches equal, valid and unchanged at BIAS
entry; validate full original baseline using local normalized copy,
then retain actual CTRL0 in all live comparisons. Final BBPLL read
must exactly match previously qualified value. No BIAS slave writes,
no new commands, no reserved bit26; legacy profiles unchanged.
Extracted worker model 14 groups PASS normal and ASan/UBSan, including
combined profile pre/mid-read master0 drift and final data refusal.
Dual-master comparison model PASS normal and ASan/UBSan, including
496 non-exempt timing bit fault injections. Checkpatch 0/0/0.
XIP build PASS 4265676 bytes SHA256
e48ad2a6d68057b933c62b1879647b17649ca1cc30995fab3ed021b89e005873.
DTB 12270 bytes SHA256
682db4694af92fad258d9f04b67be179d6c93169c78c051bd2e318daad09a10c.
Reuse existing guard in bias-read mode; no new application required.
Physical combination not yet tested. Reused active Kbuild, 3.4G free.

## Physical qualification: combined dual-master BBPLL and BIAS

Linux b4d2acb85381, BSP fe353aa. Exact candidate/SPL/DTB/guard hashes
verified on Orion. Original and candidate whole-flash digest PASS.
Three generations dual-master BBPLL comparison PASS (12 fixed reads).
Master0=master1=00c10866, route=4, selector=2d in all three.
Worker BIAS read PASS in generations 1 and 2, reg0=77 reg1=77,
final CTRL1=00c10866. Both worker harts, no BIAS slave writes.
Dwell 1134/1138/1022 ms; cumulative SAR checks 3308/6549/7085.
Owner, FE/clock pair, handoff restoration and clean detach PASS.
PREPARED_OWNER_BENCH_RC=0, kernel log screen no matches.
Exact three-span rollback and full 16 MiB flash digest PASS.
Restored Linux SMP, eth0, USB block device 30322688 sectors at
480 Mbit/s, corrected brand-independent probe PASS; UART_FREE.
FINAL_STATUS=0. No calibration or RF operation in Linux.
Private Orion s31-runtime-worker-bias-m0-20261130 evidence:
session 8870b559b5fb68d047268a2967d23864dbc9b2ac7f7bd17596d9964fd9cff4e1;
candidate UART d99967e87171ed7a093557dcf35ce843d321ec394d10bede49e3e154ca31b977;
owner f5fae0339943bebde4e10f89d5d58dcb27fa124c6bbc7dcfc2274ae1148215e7;
restored bfe2639224a2436fd6f476ec09217a09b24c33dfe8e9816c76f84f0a7452d1f0.
Next qualify fixed idempotent BIAS write control separately under the
combined exact grant/latch contract before considering changed values.

## Combined dual-master BBPLL and idempotent BIAS candidate

Linux 477f6bf507dc511fbe6e4e3e70650a09c50bb8b2.
Separate default-off esp,phy-bias-m0-test profile, dedicated owner,
released PMU, dual-master BBPLL comparison, required worker and clock
pair. Reject conflicts and changed-value ioctls. Existing BIAS_READ
then BIAS_TEST, fixed 0x77 values only, fresh baseline and independent
double readbacks after each store, final BBPLL latch unchanged.
Full resource checks before/after commands, remaining verification
deadline margin; pending-store flag pins owner on uncertainty.
No new analog command words, reserved bits, or calibration call.
Codex implemented profile and model under workspace-write sandbox;
240s limit reached after tests passed, exit 124. Independent rerun
outside Codex sandbox passed (normal and ASan/UBSan); strict
checkpatch 0 errors, 0 warnings, 0 checks. New profile model covers
7 conflicts and 7 missing prerequisites; 32 fault/deadline cases,
including grant loss after each of 15 commands, and no replay.
Legacy worker and BBPLL model PASS. XIP build PASS 4265676 bytes,
SHA256 00c6f0ccb5302ba809e6ec8eb7f2e5dd1b3101980bdf94f8d16961f0163c306f.
DTB 12275 bytes SHA256 db23038bc60df7d865f4fb636e343e3c0f07c47169eb9ddacc292dcdaa767565.
Guard SHA256 eee567d27065a2f9f17d3f64a4213253dad5c060cdfd399a5987076f7b9dd062,
byte-identical to prior qualified BIAS_TEST guard, RF_EXECUTION_ALLOWED=false.
Reuse active Kbuild, 3.4G available. Physical candidate not yet tested.

## Physical qualification: combined dual-master BBPLL and idempotent BIAS

Linux 477f6bf507dc, BSP e1c55ab. Candidate, SPL, DTB and guard hashes
verified on Orion. Original and candidate whole-flash digest PASS.
Three generations dual-master BBPLL comparison PASS (12 fixed reads).
Master0=master1=00c20866, route=4, selector=2d in all three.
The BBPLL low data nibble differs from previous boot (c1->c2);
both latch values match exactly within this experiment and satisfy
documented LOCK/END set, OVF/UDF clear predicate.
Both worker harts completed BIAS_READ then BIAS_TEST, including
four fixed stores total (0x77 to each of reg0 and reg1 on each hart),
independent double readbacks of both bytes after each store, and
exact final BBPLL latch. No changed-value BIAS store or calibration.
Dwell 1101/1124/1017 ms, cumulative SAR checks 8738/17409/17945.
Owner, FE/clock pair, handoff restoration and clean detach PASS.
PREPARED_OWNER_BENCH_RC=0, kernel log screen no matches.
Exact three-span rollback and whole 16 MiB flash digest PASS.
Restored original Linux SMP, eth0, USB 30322688 sectors at 480 Mbit/s.
UART_FREE, FINAL_STATUS=0. No new build tree; 3.4 GiB available.
Private Orion s31-runtime-worker-bias-m0-control-20261130 evidence:
session cb65e561fc24618f5340dc6031facecc0551809bdb068e36c637b9bcb6b780a4;
candidate UART 292da14c903c296456e57c29466a188a2ac039cca0aa1231ea144fed48a8948e;
owner b159a9970e41fd96c6c0046e3ddee059d407bad2df1ccc5181ddb8e0451dc44b;
restored d127483cedbe80db529be27bb276fd5d1d15eeb5abf0d88a49149f8fd1509e4e.
Idempotence does not prove a changed value reaches the analog slave.
Next gate: review the earlier failed bit1 experiment and design a
separate opt-in, diagnostic changed-value test using the combined
validated contract; verify readback and exact inverse, no blind replay.

## Combined reversible BIAS changed-value candidate

Linux 4fff57b40db89675195d3ae0bf6c4d207a74eac4.
Separate default-off esp,phy-bias-m0-bit profile admits existing
BIAS_READ, BIAS_TEST, then BIAS_BIT1 in that exact order. Historical
BIT1 ioctl name denotes reg1 test; actual changed data bit is bit3
(0x77 -> 0x7f -> 0x77), only reg1. No BIAS_CTRL or other profile
combination. Reuses physically qualified dual-master BBPLL, released
PMU, exact latch, fixed command and full verification contract.
Both pending-store and change-attempt flags remain set on uncertainty;
no blind replay or inverse if live preconditions fail.
Model PASS normal and ASan/UBSan, 21 new fault/deadline cases including
grant loss after each of 15 commands, wrong baseline, master0 drift
and wrong final latch; 8 conflicts, 7 missing prerequisites, prior
profiles pass. Strict checkpatch 0/0/0. Kernel XIP build PASS 4265676
bytes SHA256 09f9d0a3df60fa56c118b19f009f49912a9f356f714482825f85b5eafb41a4fe.
DTB 12274 bytes SHA256 5533d317ef251774c995fcf5c6cfefd1706dc6351bc08cf71f94854f20eb9e53.
Guard SHA256 8aad70e194f131e55ccaa2b4cd29f9704b6e83f5bdf5008acefba52ddd4c4e30,
RF_EXECUTION_ALLOWED=false. Reused active Kbuild, 3.4 GiB available.
Physical trial not yet qualified. On failure retain evidence, verify
full flash recovery and independent post-reset BIAS readback before
any further changed-value trial.

## Physical qualification: reversible BIAS changed-value transition

Linux 4fff57b40db8, BSP 393f7cc. Exact candidate, SPL, DTB and guard
hashes verified on Orion. Original and candidate whole-flash digest PASS.
Three generations dual-master BBPLL comparison PASS (12 fixed reads),
master0=master1=00c20866, route=4, selector=2d in all three.
Both worker harts completed BIAS_READ, BIAS_TEST and BIAS_BIT1.
Reg0 stayed 77; independent repeated reg1 reads verified 77->7f->77.
Final BBPLL latch matched the qualified dual-master reference exactly.
Dwell 1118/1115/1018 ms, cumulative SAR checks 12863/25659/26195.
Owner, FE/clock pair, handoff restoration and clean detach PASS.
PREPARED_OWNER_BENCH_RC=0, kernel log screen no matches.
Exact three-span rollback and full 16 MiB flash digest PASS.
Restored original Linux SMP, eth0, USB block 30322688 sectors at
480 Mbit/s. UART_FREE, FINAL_STATUS=0.
Private Orion s31-runtime-worker-bias-m0-bit-20261130 evidence:
session 776ab3ce0e753b2cedf8c51979dec57e5aa5c006afac1450bbcaf2b0e0a21513;
candidate UART 4f7163e0adfdfbd702746fd28df1e528809b0ec8c67774bbe6daa3fe18dc5c0e;
owner 04c7d50cb44fa0ce3d83e669fb779fcba6ef983f2265a5f3ae7c80ec5f0fa1c6;
restored 4b831d3d46e080a0f41cd748eafef77183149f818533776f53bdf2d06f3c1409.
Changed-value analog access is now physically established. This does
not prove complete vendor BIAS initialization, nor isolate which
difference caused the earlier failure. No RF calibration or scan yet.
Next prioritize the actual vendor calibration path: compare existing
guarded phy_rf_init prefix and official successful reference; determine
remaining entry/callback/resource prerequisites, then execute bounded
vendor sequence rather than repeat qualified BIAS tests.

## Actual vendor BIAS call-path candidate

Linux dcbae1a43515a90baf6c5fa63fde49901e8e9118.
After physical reg1 transition PASS, no further idempotent or isolated
reg1 repeats in this profile. Separate default-off esp,phy-bias-vnd
allows BIAS_READ then fixed no-arg BIAS_VENDOR only. Fresh 77/77 baseline,
reg0 AF then reg1 7F (the actual vendor function arguments), double
independent reads of both after each store, reverse restoration to
77/77, exact final BBPLL latch and selector. 25 commands, 4 slave
stores, grant/deadline/clock and shared-resource checks. Both uncertainty
flags retained on failure, no replay. Full original ROM calibration
is not executed: first FE/BB prefix and mode-only BBPLL selection
are substituted by already qualified kernel operations. Actual linked
phy_rf_init and phy_bias_reg_set CPU control flow stages first vendor
ROM write arguments, batches verified pair and inverse at second call,
resumes to first protected PMU load at 0x20704184 (next real routine).
No PMU write or RF; not vendor timing or production calibration.
Codex exit 124 after 300s, implementation complete; independent normal
and ASan/UBSan worker and BBPLL regression PASS (grant loss at each
of 25 vendor commands, wrong readback, profile gating and quarantine).
Strict checkpatch 0 errors/warnings/checks. Guard link and exact
disassembly checks PASS, 122 ROM assignments, RF_EXECUTION_ALLOWED=false.
Kernel 4265676 bytes SHA256 74f99f4b771ea630fe93bab25629906e17064186421599b8d259c72baa335391.
DTB 12271 bytes SHA256 14000f691f64902583a5f77d145649e118df601158a4493c4fa734bb70bc5e13.
Guard gzip SHA256 13e75d7417371619785eb19cd21c8bb46507ae9f1fb021a1500dd404b401cd35.
Physical gate not yet tested. Reused Kbuild, 3.3 GiB available.

## Physical qualification: actual vendor BIAS call path

Linux dcbae1a43515, BSP cf3245f. Candidate/SPL/DTB/guard hashes
verified on Orion. Original and candidate whole-flash digest PASS.
Both harts followed actual linked phy_rf_init and phy_bias_reg_set
CPU control flow; qualified clock/mode substitutions and batched
fixed vendor BIAS stores plus independent readbacks/inverses.
Reg0 77->af->77 and reg1 77->7f->77, 25 commands per hart.
S31_BIAS_VENDOR_PASS and S31_REAL_ENTRY_VENDOR_BIAS_NEXT_PMU_PASS
each twice, next protected access 0x20704184 in phy_open_i2c_xpd_new.
All three generations BBPLL master0=master1=00c20866, route=4,
selector=2d. Dwell 1112/1128/1034ms, cumulative SAR
checks 11238/22409/22945. Handoff and clean detach PASS.
No legacy BIAS write path, no PMU write, no actual full calibration
or vendor timing fidelity claimed. RF_EXECUTION_ALLOWED=false.
PREPARED_OWNER_BENCH_RC=0, kernel log screen no matches.
Exact three-span rollback and whole 16 MiB flash digest PASS.
Restored original Linux SMP, eth0, USB block 30322688 sectors at
480 Mbit/s, UART_FREE, FINAL_STATUS=0.
Private Orion s31-runtime-worker-vendor-bias-20261130 evidence:
session a576549bc811e8048ef725ca5a499cff0ee85c93cb0f6cf8ac07bf2b67009c54;
candidate UART fdf49c50e4a3a3a61ea1a6472b23e5aee085c7d198d33f3d2279b43f79133f50;
owner 27fb8e25cf2e93a56e26ab63c979e4310d739629a159a86a7e0edaaa6d67a886;
restored c05ab1080f786009121701fd88ade8e2b5de6bafed4f6ce14260edb1fc2fb20d.
Next gate: official SDK 08e0d30a register definitions confirm
PMU+0x184 = PMU_RF_PWC_REG (XPD_RF_CIRCUIT bits31:16 R/W),
PMU+0xf0 = PMU_IMM_HP_CK_POWER_0_REG (WT fields, do not treat as
ordinary R/W), PMU+0x208 = PMU_ANA_PERI_PWR_CTRL_REG.
Audit exact vendor branch and stable state before any new writes.

## Next dependency: RF power and SDM readiness

Static audit on Orion against official ESP-IDF 08e0d30a and ROM
20260528 rev0. Actual official Wi-Fi reference ELF
86e6d9085d08c23cac1a058efd078a35d7ff5c9fdc384790be58957ffdcca6ef
calls phy_open_i2c_xpd_new(1) from phy_rf_init immediately after BIAS.
PMU_RF_PWC_REG (+0x184) bits31:16 XPD_RF_CIRCUIT are R/W.
Official pmu_ll_set_rf_power_control uses this field.
PMU_IMM_HP_CK_POWER_0_REG (+0xf0) is NOT ordinary R/W:
bit3 TIE_LOW_XPD_BB_I2C and bit28 TIE_HIGH_XPD_BB_I2C
are WT, as are other XTAL/retention fields. Do not copy raw vendor
read-modify-write or infer trigger state from register readback.
PMU+0x208 bits30/31 are R/W; currently released c0000000 in qualified
Linux profile, so vendor conditional release branch need not be replayed
if exact live state is verified.
ROM phy_wait_i2c_sdm_stable (body 0x2f823e76; jump 0x2f8016a0)
samples counter MMIO 0x2010d800, reads SDM slave 0x63 via master1,
register 0, and returns if data equals 0x5b OR counter difference
exceeds 0x270f (9999 counts, units not yet qualified). Its void return
does NOT distinguish timeout. Linux must independently bound the poll
and verify the observed value, not assume a return proves readiness.
Next reference: observe RF_PWC and clock power state at entry/return of
actual vendor power routine in official Wi-Fi path; compare against
Linux before defining mediated transition. No PMU writes or new flash
performed in this audit. Preserve MPLL/PSRAM, SAR, and XTAL, and avoid
unqualified WT trigger writes. Existing vendor BIAS physical PASS remains
valid, but original timing and persistent calibration state not proven.

## Physical official reference: RF power and SDM readiness

ESP-IDF 08e0d30a, standalone official Wi-Fi init/start/stop/deinit.
Wrapped phy_open_i2c_xpd_new only to sample before and after the
original function; no added PMU or analog slave writes. Retained
earlier BIAS and register_chipv7_phy instrumentation. Exact linkage
verified in ELF (phy_rf_init calls wrapper at 0x400107de).
Full calibration mode=2 result=0, one calibration, two BIAS calls,
two RF power calls. No association or scan.

| Sample | calibration entry | calibration return | wakeup entry | wakeup return |
|---|---|---|---|---|
| Time us | 164210 | 164329 | 366532 | 366549 |
| Argument | 1 | 1 | 0 | 0 |
| RF_PWC | 00000000 | ffff0000 | 00000000 | ffff0000 |
| CLK_STATE0 | 91580002 | 91580002 | 91580002 | 91580002 |
| CLK_STATE1/2 | ffffffff | ffffffff | ffffffff | ffffffff |
| CLK_STATE3 | 33330000 | 33330000 | 33330000 | 33330000 |
| HP clock power | 19c00000 | 19c00000 | 19c00000 | 19c00000 |
| PERIF_I2C | c0000000 | c0000000 | c0000000 | c0000000 |
| CTRL1 | 017f016a | 005b0063 | 017f016a | 005b0063 |
| CONF1 | 00fffeff | 00ffffef | 00fff7ff | 00ffffef |
| CONF2 | 0003fa04 | 0003fa04 | 0003fa04 | 0003fa04 |

119us calibration branch, 17us wakeup branch. Last CTRL1 command
latch indicates a completed SDM reg0 read of 0x5b; not an independent
additional read. CLK_STATE0 bit28 set throughout snapshots; no proof
of transient state during the call. WT register 0xf0 is not read as
ordinary state. Linux must compare actual live power/clock state
rather than copy IDF HP clock power or routing. Vendor final RF_PWC
ffff0000 is physically observed, but not yet qualified in Linux.
Source and capture validator: experiments/s31-native-radio/vendor-phy-oracle-rf-power.
ELF SHA256 fcf82143d9a9e1a3e141dc61d6e954620867ec03ec2787cb2bb0cd5bf411dd2f,
app d21dc61fbf79fe6a3edeaa40bbe7d50d373cf9e0e5d46a64c38fd2f34e590145.
Original full-flash digest PASS, candidate spans verify PASS,
reference validator PASS, exact rollback whole 16MiB digest PASS.
Restored original Linux SMP, CramFS, Ethernet and USB HS 480 Mbps,
UART_FREE, FINAL_STATUS=0. Orion private s31-phy-oracle-rf-power-20261130/bench:
session 6f79ce602b8f1cdfd54933ff7d96f9204f3e2998fee574b8f4cfa0bb92484950;
oracle 1fe2a7fd9252321008db44f1a2a1b27d891be1d1fddfa875422e50e936fd38b8;
UART 708bbd8144d68cae16d61e266f75b4892ec2d4a105d67025d585d118add351e5;
restored 9dbde4f88634b60d4cab0c02a6025da4145454c398f899d18fc2e2c34f625232.
Next: Linux controlled RF_PWC baseline, SDM read/poll with exact
selector and restoration, then qualified power transition. No blind
WT replay. No production calibration or RF operation in Linux yet.

## Linux RF power and SDM qualification candidate

Linux 790d468450d41afd62ea1b80c5999450718edabb.
Separate default-off esp,phy-rf-pwr profile reuses BIAS_VENDOR
after BIAS_READ. With AF/7F independently verified, require RF_PWC
zero, BB_I2C power state bit28 already set, stable four clock-state
words and exact Linux HP/peripheral power. Wait 100us minimum;
write RF_PWC ffff0000, read SDM reg0 twice via master1 selector ffed,
require exact independent agreement and 005b0063 for ready. Restore
RF_PWC zero, selector and BIAS latch, inverse BIAS stores and final
BBPLL. No WT/peripheral PMU writes or raw vendor routing; no MAC/scan.
Stable wrong SDM value restores and returns ENODATA; uncertain
completion pins owner and requires reset. 100ms software verification
window and corresponding lease margin selected because prior Linux
full checks take milliseconds; not a hard hardware cutoff or vendor
timing reproduction. Codex timeout 240s, LSan under ptrace failed
in its sandbox; independent normal and ASan/UBSan tests PASS,
17 RF power scenarios, legacy regressions, BBPLL models PASS.
Checkpatch 0/0/0. Kernel 4269772 bytes SHA256
fa4ca930b489f9d8b1775b04d2811e322efb9025145700ff89387a983ad3da51.
DTB 12269 bytes SHA256
49ceb87359bf08558d6813399d511b1c8f0cedc32e2036c6a4cc98cc77914950.
Guard gzip SHA256
0f2021d3f0a65e655914eddd3a759d156ec03ab975c100132eb9836ac6a9ef5e.
Stripped guard SHA256
2c159e4a524aa711d5827bece64bc97d845bc6e536ba7cd5091c867af571284a.
122 ROM assignments, raw vendor PMU routine guarded; RF_EXECUTION_ALLOWED=false
refers to unmediated vendor execution, not absence of physical RF power.
Active Kbuild reused, 3.3 GiB free. Physical trial pending.

## First Linux RF power physical trial — precise status boundary

Linux 790d468450d4, BSP 3dae501. Full original and candidate 16MiB
flash digest PASS. SPL/DTB/guard reconstruction and hashes PASS.
Core0 BIAS_READ passed (77/77, BBPLL 00c20866).
RF_PWC baseline 00000000; clock states 91580002/ffffffff/ffffffff/ffff0000.
The combined profile reached the midpoint with AF/7F verified,
but the full check refused ANA_CONF0=2900e408 (expected 2100e408).
All other five-word clock sample values matched: FE400=1e7,
FE800=7, HP=5dc00000, PERI=c0000000. XOR=08000000.
Official SDK 08e0d30a components/soc/esp32s31/include/modem/
i2c_ana_mst_reg.h defines ANA_STATUS0 bits31:24 RO and
ANA_CONF0 bits23:0 R/W. Thus the observed difference is in RO
status, not a change to the writable configuration. Meaning of the
individual status bit is not documented. The log does not identify
the exact RF probe substep or prove the power store completed;
no SDM result and no core1 trial. Owner correctly pinned, no
blind inverse. Need exact stage diagnostics and bounded acceptance
of only the observed RO status transition, with all other bits
and RF_PWC checked. Do not mask the whole status byte or change
MPLL/PSRAM. Post-power-off state remains unqualified.
PREPARED_OWNER_BENCH_RC=1, FINAL_STATUS=1 (failed experiment).
Exact rollback whole flash digest PASS; restored Linux SMP,
Ethernet and USB HS 480 Mbps PASS, UART_FREE.
Orion private s31-runtime-worker-rf-power-20261130 evidence:
session f678c236f57d0733ccffbd336907f2ddb464bb8f1b3d067c47f8af3f6f93971e;
UART 6231ea2bedcae3006967d5a061e9b5bf07d3bbf950293b565420a081458a490d;
owner 02b1f83610191097b02bf8f56b1d3f326ac3e7417c97b329119b54f879bda7cb;
restored 5dbbe15dae32617a02567c10a4f92c1c2ddca6d56845b5691bf637ac5a48bfe2.

## RF power status correction candidate

Linux 04b663fd8375f9753e91971c3f2a12ad44759f8c.
Permit exactly ANA_CONF0 2100e408->2900e408 only after RF_PWC
ffff0000 and clock-state readback verification and before power-off.
Both independent samples must agree in full. Other bits, all
writable configuration, and original power-off status remain exact.
No extra PMU/analog stores. Require remaining full verification
window before enabling RF. Add explicit midpoint failure stage
0=entry,1=pre-power,2=power readback,3=post-power check,
4=timing,5=first SDM,6=second SDM,7=off verification,8=BIAS latch.
Model normal and ASan/UBSan PASS: 21 RF cases, including exact
observed status transition, wrong RO bit, premature bit27 and
sticky bit27 after power-off. BBPLL and legacy models PASS.
Checkpatch 0/0/0. Kernel 4269772 bytes SHA256
3e06239896b560967085ca258275bee1e14d00796a95aeb8ca4bccda704cf135.
DTB and guard unchanged from previous RF power trial. Reuse active
Kbuild. No assertion about bit27 meaning or SDM readiness until
physical confirmation.

## Physical RF power and SDM readiness — first success, off check pending

Linux 04b663fd8375, BSP c400ff8. Candidate and original whole-flash
digest PASS. Core0 BIAS read 77/77 and BBPLL 00c10866.
RF_PWC baseline zero, clock words 91580002/ffffffff/ffffffff/ffff0000.
Stage 7 failure logged sdm=005b0063, proving both independent reads
agreed on 5b with verified RF_PWC ffff0000 and full resource checks.
The off write was issued, zero RF_PWC and clock match passed, then
analog index4 (TIMING1) got 06000000 expected 07000000. Exact RO bit24
transition, not writable config. No second hart or complete BIAS
inverse claimed. Owner pinned; no further stores. FINAL_STATUS=1.
Rollback whole 16MiB digest PASS; original SMP, Ethernet, USB HS
480 Mbps, kernel log screen and UART_FREE PASS.
Private Orion s31-runtime-worker-rf-power-status-20261130:
session f678c236f57d0733ccffbd336907f2ddb464bb8f1b3d067c47f8af3f6f93971e;
UART 114a95f43e40284422e77aab1fde32dd449aaee859d3378c659d1c6b0767c81e;
owner 887fa4d4a69b75604bb13406d77be977c329ec7b79711f2fca61fd65e3134076;
restored edb2f0b3845a118b2adf68937e74b633fd6edb569641b8a69c21fcaba5a403f2;
restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c.

## RF power-off timing correction candidate

Linux 46ffd0e50066d4854dfd35017889bd4c27b8b574.
After the verified power-off write and exact power/clock check,
accept the previously observed TIMING1 07000000->06000000 transition
only with original BIAS timing 06000000 and two agreeing reads.
All other timing bits, resource checks and final baseline remain exact.
No added stores. Extracted model normal and ASan/UBSan PASS, 23 RF
cases including the observed transition and rejection of other bits.
BBPLL regression PASS. Strict checkpatch 0/0/0. Kernel 4269772 bytes
SHA256 9cc842f979b797b5a0ea04db89210ea64c341c700232958123f1d1523887a591.
DTB and guard unchanged. Reused Kbuild, 3.3 GiB free.
Physical qualification of this correction remains pending.

## Physical repeat: SDM ready; off status transition is asynchronous

Linux 46ffd0e50066, BSP b515c4e. Original/candidate whole flash
digest PASS. Core0 again reached stage 7 with sdm=005b0063, confirming
two independent matching reads while RF_PWC was enabled. Power-off
verification again reached the analog sample comparison: TIMING1
got 06000000 expected 07000000. Thus the initial off snapshot did
not reliably capture the subsequent RO bit24 transition. The prior
model changed the bit synchronously at the off store and missed this
timing. No core1 test or final BIAS inverse. Owner pinned; no replay.
Full flash rollback, restored SMP0-1, Ethernet, USB HS, UART_FREE PASS.
FINAL_STATUS=1. Private Orion s31-runtime-worker-rf-power-timing-20261130:
session f678c236f57d0733ccffbd336907f2ddb464bb8f1b3d067c47f8af3f6f93971e;
UART 0a280eec58a31de896b5edf90cb10e0e1bc526630b3d317416e20acaf10400b6;
owner 59060bb40e5049ec33b4b3a06760dd17f2e18e21be6749dc2eea23df0be72a63;
restored 38f639943e4287b4da3e7482a242d78d88068474a17dc0a525a544c45c3cbe16.

## RF power-off asynchronous settling candidate

Linux f228e64f95997f0e62d50385a84d56ef5216562d.
After checked RF_PWC zero, wait for two exact original TIMING1
06000000 reads, accepting only prior observed 07000000 while waiting.
Bounded by existing power window and lease, with grant, clock and
power verification every iteration. No new stores or broader mask.
Full resource verification and BIAS inverse remain required.
Model corrected to represent normal off status returning to idle,
and tested separately for delayed transition, permanently set bit,
and grant loss while waiting. Normal and ASan/UBSan PASS, 26 RF
cases; legacy BBPLL and BIAS regression PASS. Checkpatch 0/0/0.
Kernel 4269772 bytes SHA256
60433a3956978bb3ee2ef2d9b2b68463142d9eda76ed7258fcc455d4280a5845.
DTB and guard unchanged, active Kbuild reused, 3.3 GiB available.
Physical qualification pending. Core0 SDM readiness demonstrated
twice on preceding candidates, not a complete calibration.

## Physical asynchronous RF off qualification — final BBPLL boundary

Linux f228e64f9599, BSP 9e68088. Original and candidate whole-flash
digest PASS. Core0 BIAS read 77/77, BBPLL initial 00c10866.
RF_PWC baseline zero, clock words 91580002/ffffffff/ffffffff/ffff0000.
The previous stage-7 refusal was not repeated. The RF midpoint
(including both SDM reads, power-off and BIAS latch restoration)
returned successfully and the sequence reached final BBPLL
comparison after BIAS inverse checks. Final status 00c20866
differed from initial 00c10866, so exact reference verification
failed, uncertainty flags retained and owner pinned. No core1
qualification or full restoration of analog state claimed.
Both values have previously been seen at valid initial BBPLL
comparisons on different boots, but this intra-session change
requires independent dual-master verification and status-field
audit before any acceptance rule is changed. Do not mask blindly.
Whole 16MiB flash rollback PASS; restored SMP0-1, Ethernet,
USB HS 480 Mbps, kernel log screen and UART_FREE PASS.
FINAL_STATUS=1. Private Orion s31-runtime-worker-rf-power-settle-20261130:
session f678c236f57d0733ccffbd336907f2ddb464bb8f1b3d067c47f8af3f6f93971e;
UART 81b23244bc48557022fcf0c7a5feb020c26ca0d0ebdc267d37f304d2d5b0ef9b;
owner 117c780bcdfec8c197afbb24aa7d857c95d6ba337e23b779616084ecac41fdd3;
restored e3a656735332cf0ba2e5b5943abf26dbc317df81e3bb288d68c3851e9a27c53c;
restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c.

## RF-only final BBPLL qualification

After RF off settles and both BIAS inverses are verified, read
BBPLL register 8 twice on master1 and twice on master0 using the
qualified selector and route sequence. All four full result words
must equal the valid initial word or match the observed transition
from 00c10866 to 00c20866. The SDK's esp32s31 regi2c_bbpll.h
documents underflow (bit 4), overflow (bit 5), CAL_END (bit 6),
and LOCK (bit 7). Bits 3:0 are undocumented in that header.

Check live grant and lease, FE/BB, both analog command latches,
RF_PWC=0 and all four captured PMU clock words around the final
operations. TIMING1 must return to 06000000 at selector 2d.
While BBPLL is selected, the qualified RO bit 24 can also be set.
Restore selector 2d before restoring route 4. Publish both held
latches and clear pending state only after the final restore is
verified. The RF profile reserves 100 ms of additional lease time
for this check. The physical RF dwell and guard ABI are unchanged.
The final evidence line begins with "modem-worker rf-final-bbpll".
This change is qualified by the offline model only.

Linux candidate b955399b0aa76beca780a1671188fe2e89d6206a.
Codex exit 0. Sandbox LSan ptrace limitation; independently repeated
normal and ASan/UBSan tests outside sandbox: 161 RF cases PASS.
Initial BBPLL comparator regression PASS. Strict checkpatch 0/0/0.
Kernel compiled using existing Kbuild, 4269772 bytes SHA256
92f4594f378da0b4e8a1f99b10851412b13af557c72266cd4ac313cf0bbae9ed.
Unchanged DTB and guard. Delta transport prepared, 835 lines.
Disk 3.1 GiB available. Physical qualification still pending.

## Physical RF final dual-master attempt

Linux b955399b0aa7, BSP aa79407. Original and candidate whole-flash
digest PASS. Core0 initial dual-master BBPLL 00c10866, BIAS 77/77;
RF_PWC baseline zero, clock words 91580002/ffffffff/ffffffff/ffff0000.
The combined operation failed without a final dual-master success
line or explicit final-stage diagnostic. No previous RF midpoint
or inverse error was logged; control flow suggests refusal in the
new final check, but exact step and result are not yet established.
Do not infer that the four reads completed. A possible issue is
the final per-read deadline including full resource checks; audit
with stage-specific instrumentation before changing any limits.
Owner pinned, no core1 test. Whole 16 MiB rollback digest PASS,
restored Linux SMP0-1, Ethernet, USB HS 480 Mbps and UART_FREE PASS.
FINAL_STATUS=1. Private Orion s31-runtime-worker-rf-power-bbpll-20261130:
session f678c236f57d0733ccffbd336907f2ddb464bb8f1b3d067c47f8af3f6f93971e;
UART e81cf75ec4da959110d796f39593f6575ba589a2ddcf1de9833ba033198d9eb9;
owner 6c1fefda865420375c4caaa107654f54a55504af69d6edce04f3154a51cea08b;
restored 727b779e4a18ee0ca37824fe0318cafc5aa62f0416139437dc5ffbfda395dd23;
restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c.

## RF final refusal diagnostics candidate

Based on Linux b955399b0aa7 and BSP ba0d915. The RF-final worker
records the failed stage and first failed check in the existing
short-circuit order. Per-read diagnostics include the master, zero-based
read index, command, expected latch before the store, reference result,
last sampled latch, and ktime durations for precheck, busy polling, and
postcheck. The sampled flag indicates whether the poll reached a latch
read. The full BIAS resource check remains a composite predicate with
its existing detailed error messages. The poll distinguishes live lease
verification, individual PMU predicates, the session deadline, and the
per-read deadline. Success timings are emitted after selector and route
restoration have been verified. The diagnostic uses existing latch reads
and adds no MMIO, stores, or replay. The existing word acceptance,
deadline values and comparisons, and hardware store order are retained.

The pinned ESP32-S31 SDK header
`components/soc/esp32s31/include/soc/regi2c_bbpll.h` defines BBPLL reg8
bits 7:4. A high nibble of 0xC means LOCK and CAL_END are set and
overflow and underflow are clear. The S31 header leaves bits 3:0
undocumented. The analogous ESP32-S3 CAL_CAP field supplies a
hypothesis for those bits. S31 evidence is needed to establish their
meaning. The diagnostic candidate retains the full-word checks,
including the pinned 00c10866 to 00c20866 transition and agreement
across all four final reads.

After hardware evidence identifies the refusal, evaluate a separate
gate for documented semantic health and independent command and
session deadlines. Use the measured check and polling times to
determine where each deadline should apply. Qualify any semantic or
deadline change as a separate candidate.

Offline verification passed all 161 RF cases and the initial BBPLL
comparator regression in normal and ASan/UBSan runs. Leak detection
was disabled for the sanitizer runs because the sandbox uses ptrace.
Both diffs passed strict checkpatch with zero errors, warnings, or
checks. Hardware qualification is pending.

Linux diagnostic candidate 8e29832874b74ed2e234944fa624b4b82ccaa0ef.
Codex exit 0. Independent normal and ASan/UBSan runs PASS (161 RF
cases and BBPLL regression). Checkpatch 0/0/0. Existing Kbuild
reused; kernel 4269772 bytes SHA256
5f562182c0dc1fbc2e3efe08ef6ba4f99aeb69f3a416b31e414303e17c3b9bc0.
DTB byte-identical to previous trial. Guard unchanged.
Transport delta verified, 1067 lines. Physical trial pending.

## Physical diagnostic: final BBPLL read deadline confirmed

Linux 8e29832874b7, BSP d2ea96e, original/candidate 16 MiB
flash digest PASS. Core0 BIAS 77/77, initial BBPLL 00c10866,
RF_PWC baseline zero, clock words 91580002/ffffffff/ffffffff/ffff0000.
The final BBPLL master1 read 0, command 00000866, reported
stage=postcheck failed=read-deadline before=0077016a
expected_result=00c10866 sampled=1 actual=00c20866
pre/poll/post_us=6286/260/6106.
Thus the combined 10ms deadline expired after a successful command
echo and full postcheck. Total measured 12652us; only 260us in the
poll phase, which also includes checks, not a pure hardware latency.
Both results have documented LOCK/CAL_END set and overflow/underflow
clear. Exact four-read agreement remains unqualified; no core1 test.
Do not infer low nibble semantics from S3 alone.
Next candidate should retain lease and resource verification, use a
separate bounded hardware polling deadline and bounded overall
final window, and accept documented functional health while logging
individual unknown-nibble observations. Qualify changes separately.
Owner pinned on refusal; original 16MiB flash restored exactly.
SMP0-1, Ethernet, USB HS 480 Mbps and UART_FREE PASS; FINAL_STATUS=1.
Private Orion s31-runtime-worker-rf-final-diagnostic-20261130:
session f678c236f57d0733ccffbd336907f2ddb464bb8f1b3d067c47f8af3f6f93971e;
UART 750f8c2553dbaf44470c3fda30f051a1677af97aa500756604a2ee220538af34;
owner 5a73630867d290c3af61b00513b3d6812c9c4769ad6c5b55b616d8fdcf7bacc1;
restored c4e1be3bc3773e2babb08f444abe2458a2605512e1664eae329c0cbed50ee1f3;
restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c.

## RF-final functional verification candidate

Based on Linux 8e29832874b7 and BSP af8ae41. The diagnostic sampled
master1 read 0 as 00c20866 after 6286/260/6106 us in precheck, poll and
postcheck. Its whole-read 10 ms limit rejected the completed command.
The RF-final command now gets 10 ms from immediately before its
REGI2C store through observation of BUSY clear. Precheck and postcheck
use the overall final deadline and the original session deadline.

Reserve 150 ms of the existing lease for final verification, with a
fresh budget check at entry. The final window covers entry through
verified selector and route restoration. Four 10 ms command budgets,
eight full per-read checks and six full boundary checks at roughly
6.3 ms each account for about 128 ms. The 150 ms cap leaves about
22 ms above that estimate. The single observed hardware read supplies
an estimate, so a slower board or delayed resource check can still
cause refusal and leave the owner pinned. The RF-on SDM sequence
continues to use its existing 100 ms whole-window deadline.

Each of the four fresh reads must independently have BBPLL reg8
bits 7:4 equal to 0xC and exact command echo and remaining non-data
bits. Bits 3:0 of reg8 are logged raw and have no assigned meaning.
Existing precheck and postcheck latch comparisons still verify the
actual per-master latch words. The final result publishes the second
raw read of each master to its own held analog and compare latch
slots after restore verification. The exact initial comparison and
BIAS admission gates still run before this once-per-hold RF command.
Expiry and restoration compare the live snapshot against each
master's own recorded latch. The worker guard consumes the existing
return code, which still requires the exact SDM ready word.

The extracted model exercises independent healthy low nibbles on all
four reads, expiry restoration with different held latch words,
10.2 ms precheck and postcheck phases with BUSY clearing at 260 us,
stuck BUSY, a late completion sample, final-window expiry, session
expiry, resource drift and each documented unhealthy flag. Physical
qualification is pending on both cores. This bounded diagnostic
does not establish low-nibble semantics or production RF readiness.

Linux functional candidate 666bdff60e3ea8c403340b57e0822b496c727e03.
Codex exit 0. Independent normal and ASan/UBSan runs PASS (171 RF
cases and BBPLL regression). Checkpatch 0/0/0. Existing Kbuild
reused; kernel 4269772 bytes SHA256
d60fdc0c5f64afacd2218f6feaaa23c1a67cc2425bcaf98f14bedcce2d68f71e.
DTB and guard unchanged. Delta transport prepared, 704 lines.
Physical qualification pending. 150 ms final window is an
experimental engineering budget, not a measured hardware limit.

## Physical RF functional final qualification — PASS on both harts

Linux 666bdff60e3e, BSP be5b1dd. Whole 16 MiB original and
candidate digest PASS. Core0 initial dual BBPLL 00c10866, both
final masters 00c20866; core1 initial/final both 00c20866.
Both BIAS baselines 77/77, SDM ready 005b0063, RF_PWC restored
00000000, clock state 91580002/ffffffff/ffffffff/ffff0000.
Eight fresh final BBPLL reads passed documented functional health,
exact echo and individual latch chain. Master/read order 1/0,1/1,
0/0,0/1 on each hart; all eight actual words 00c20866.
Core0 pre/poll/post microseconds:
7988/350/8324, 8233/260/6787, 5851/258/6203, 5855/591/5878.
Core1: 6013/257/5747, 6142/257/5873, 6019/257/5756,
6027/257/5748. Polling phase includes resource checks, not pure
REGI2C hardware latency. Split deadlines resolved prior refusal.
Final route 4, selector 2d. Three runtime cycles PASS, dwell
1125/1127/1018 ms, cumulative SAR checks 13658/27249/27785.
Handoff restored exactly. Real entry guard reached next vendor PMU
boundary twice; original unmediated vendor routine remains guarded.
No full calibration, scan, RFPLL or RF TX/RX qualification claimed.
No independent physical healthy-nibble variation across final reads
observed; model covers variation. PREPARED_OWNER_BENCH_RC=0.
Original whole 16MiB flash rollback digest PASS, SMP0-1, CramFS,
Ethernet, USB HS 480 Mbps and UART_FREE PASS; FINAL_STATUS=0.
Private Orion s31-runtime-worker-rf-final-functional-20261130:
session 349b00af572b41f36bb11254971c3ad4664357c21d4653435b97040edfa86190;
UART 0cfca1f07f32f7ad10535362ca2534b2c224248af46d66052ee2081147d7130b;
owner 93fb31631a71502ca84285d15874b8fb8b21c3e5f5b19d847a33c1d4387dd0a8;
restored 461f7347ff801b81a0cf0e2b62f0335a2d4e02492b1d2d238e032114eeafc9cf;
restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c.
Next: map exact vendor continuation beyond power/SDM boundary,
qualify retained power context and subsequent RFPLL setup without
replaying the reversible trial as production calibration.

## Physical reference: SDM through RFPLL charge-pump calibration

Official SDK 08e0d30a74ad0bfd5a34933142b80f45619ee410, ECO0.
Standalone Wi-Fi init/start/stop/deinit succeeded with 13 instrumented
direct calls in phy_rf_init, in verified linked ELF order. Wrappers
record before/after PMU and known gated analog-controller registers
with no added analog writes or slave operations. RV32 integer ABI
argument/result registers preserved; linker archive extraction
required explicit -u for the first wrapper. Initial link failed,
corrected rebuild passed. All 13 actual return addresses matched.
RF_PWC upper 16 bits remained ffff at every sampled boundary.
CONF2 remained 0003fa04 (vendor routing, not Linux routing).
See experiments/s31-native-radio/vendor-phy-oracle-rfpll/reference-stages.txt.
Times include observation overhead; these are sampled intervals,
not hard timing limits. In order, microseconds:
PBUS clear 17, REGI2C clock select 9, BBPLL setup 22, ADC rate 19,
I2C master init 9, PWDET 11, FE 12, temperature init 60,
TX power background 10, RC set 38, filter DCAP 95, I2C init1 134,
RFPLL charge-pump calibration 93. The local phy_rc_cal_init and
intervening RFPLL reg15 read remain in the real sequence, but were
not individually wrapped. RFPLL last controller latch 00730f62
is an observed latch, not independent evidence of RFPLL lock.
The official API completed mode 2 result 0. No scan/association;
calibration may emit RF. Reference does not establish Linux RFPLL
readiness or semantics of undocumented status values.
Linux's previously qualified reversible RF probe turns RF off
and restores BIAS before returning; the official continuation
keeps RF powered. The next Linux candidate must extend the same
owned powered context, preserve SAR/PSRAM/MPLL and SMP invariants,
and use functional health and bounded transactions rather than
exact analog-state identity. Do not copy vendor global route
0003fa04 or whole-register configuration blindly.
Original full-flash digest and restored Linux SMP0-1, Ethernet,
USB HS and UART free passed. FINAL_STATUS=0.
Private Orion s31-phy-oracle-rfpll-20261130:
ELF 7be25054bd58e3b0ded1375c33148cf4e510a8ac93eeffa355ece03d1ee54203;
app 297e566712947333684b840d6daa904acb7e29453d8a314144ec9fc6a7ec9108;
session 4c17f26fff02f20f9591b649d7016cc45d086194ba3cc6fd08404f3418f1f35c;
UART b278ff290054d6eac88a6859063ba55c21cb97857ea7c84932bb3e76a0328516;
oracle 570fe09256c16bd75679abe64bdad06d83604324af2e0859cf80fd003877ed18;
restored 320a770f081bca897abca1d1839103121e8adbf58d76af209035ba0ba06d6afd;
restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c.

## Linux powered continuation baseline

Baseline is physical PASS Linux 666bdff60e3e and BSP cc8d33b.
The pinned official ECO0 ROM ELF (esp-rom-elfs/20260528) SHA256 is
a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87.
Private rom-continuation.txt SHA256 is
dd7be629387895decc908a34e61500c1eb259409061e390d6af655e5c15900b9.
The ELF and disassembly stay private.

The optional esp,phy-rf-observe property requires esp,phy-rf-pwr and the
existing FE observation profile. It samples after both SDM reads agree
on the qualified ready word, while RF_PWC is on and both checked BIAS
stores are still in effect. Twice read FE offsets 0x884, 0x890, 0x448
and analog offsets 0x24, 0x28, 0x2c, 0x18. These are the PBUS command
latch and status, FE ADC-rate control word, three REGI2C timing words
and analog master setup word. The existing exact DT resource checks
require FE 0x20100000/0x894 and analog 0x2010f800/0x40. The final FE
read occupies bytes 0x890 through 0x893. The overlay adds one boolean
to the validated bench DTB without changing its register tuples.

The first write boundary is PBUS clear. The ECO0 command uses a
trigger at 0x20100884 bit 1 and completion at 0x20100890 bit 31.
The reference clears twelve target fields across six selectors in
debug mode, then switches to work mode. Its wrapper captures REGI2C
latch/selector/route, so the unchanged reference words around the
17 us PBUS interval provide no target readback. The command latch
does not capture the pre-clear contents. The cached material has
the mode-helper entry points but no verified inverse for the
addressed PBUS state or the complete mode transition. A command
latch read or deasserted BUSY therefore cannot qualify a reversible
clear. The Linux snapshot issues no PBUS or new REGI2C command.

The next ROM stage edits SDA side guard and SCL pulse duration in
both software masters and the hardware master, per the cached SDK
i2c_ana_mst_reg.h. This differs from selecting the already-checked
MODEM_SYSCON 160 MHz source. Saving three digital words does not
establish ownership of all users of that shared timing. BBPLL host0
slave 0x66 reg4 bits 3:2 are cleared by the next stage. The cached
regi2c_bbpll.h names other fields in reg4 but leaves those two bits
unnamed. A controlled masked change needs a qualified route, a
verified save/readback/inverse and independent BBPLL health, with
the impact on other clock users established first. ADC-rate setup
also writes those BBPLL bits and changes FE+0x448 bits 1:0. Master
setup changes 0x2010f818 bits 10:9 and 6 in a common configuration
word with live read-only status. Both stages remain deferred.

The profile reserves 30 ms of lease time for sampling. The original
100 ms SDM deadline is retained, and the RF window through the
inverse grows by 30 ms once a valid SDM pair admits observation.
Sampling has its own 30 ms phase cap and does two fixed passes without
polling. Existing final BBPLL hardware polling and final phase
deadlines remain separate. Full resource and session checks bracket
the snapshot. Unavailable or unstable data, a set trigger or BUSY
sample, or a local sampling deadline yields ENODATA after the normal
RF-off, BIAS inverse and final dual-master BBPLL checks complete.
Loss of the verified context, session or RF window, or a failed
inverse, follows the existing fault quarantine and keeps the applicable
uncertainty flags set. An idle snapshot is diagnostic and establishes
neither PBUS target contents nor RF silence. The guard continues
to stop the vendor routine at its existing boundary.

Physical qualification is pending. For the next authorized bench,
run the known-good profile as control, then apply
wifi-runtime-worker-rf-observe.dtso to the same qualified RF bench
DTB and use the same RF-power guard and prior per-hart owner sequence.
Keep the verified rollback available. On each hart, capture generation,
SDM and the seven raw words with the phase time. Require an idle
snapshot, the normal RF-off and BIAS inverses, healthy BBPLL lock and
calibration status on both masters, exact selector/route recovery, and
normal lease expiry and release. Check SMP, SAR and the prior Ethernet,
USB and rollback criteria. Treat any guard refusal or quarantine as
a stop condition for the candidate. Preserve per-hart raw observations
without requiring cross-hart word identity.

Before advancing to a PBUS write candidate, audit the official mode
body and a supported PBUS target-read primitive against the pinned ROM.
On the separate official reference, capture mode and latch/status
before and after clear, and establish how to obtain and verify all
twelve original target values with TX/RX disabled. Establish which
targets and mode fields Linux can exclusively own and safely restore.
Those results are the prerequisite for a bounded PBUS-only write
candidate. Shared REGI2C timing needs a separate ownership decision.

## 2026-11-30: physical powered PBUS observation and vendor readback

Supersedes the pending physical qualification above. Linux 40cdf55113c33c8bd7b3a6e1db0c1ad72a6bedff; host worker model 171 RF power cases plus 15 observation cases PASS; BBPLL independent model PASS. Incremental XIP build PASS. Candidate DTB 12300 bytes, XIP 4273868 bytes, SHA256 ae21a109a481036fa5fa3f1629ea489d8dae6b6c1c0c1a0cefaab56165d4505c and 7a83c2a35d1f979df826ab7449eda1d73c24a9dcb842d5b42b8e84b14e4dd0f6. Extended exact erase-span rollback from the verified full backup: DTB 0x300000/0x4000, XIP 0x500000/0x414000; SPL unchanged from prior qualified candidate. Verified baseline and candidate whole 16 MiB digests.

Both harts (generations 1/2) returned idle PBUS command/status 5ffa0000/00800a50, ADC 16100000, timing 00000042/00000042/00000042, master 2900e408, elapsed 12666/12689 us. RF-off and BIAS inverse PASS, BBPLL four reads per hart all 00c20866, route/selector recovery PASS, three BBPLL and runtime cycles PASS, prepared-owner and handoff PASS. Whole original flash digest restored, SMP0-1, Ethernet, USB HS and runtime PASS, UART free, FINAL_STATUS=0. Private Orion s31-runtime-worker-rf-observe-20261130 session SHA256 c86fa7fccebae2651c6e716e3822dbe6eefb7c37aea83900bbdf638952d94f21; owner 6838124d35a1067fde37ed4e7b089d0c100f9594d6ff0b2d4fcbedbc8ec91ba9; restore verification 6b7bf4f52b672b199f47a50cbacbf435fb3c7598d17b13385e8e3190eed84a06.

Pinned ECO0 ROM inspection identified phy_pbus_rd as a direct read of nine-bit fields in FE+0x894..0x8a4. The present Linux FE mapping ends at 0x893, so do not read past it. Selector 5 banks 1/2 alias the same observed field; twelve commands therefore have eleven distinct mapped read fields. Six separate configuration words at FE+0x854..0x868 are saved/restored by the vendor helpers; they are not established as the force-test target storage. Force-mode entry changes FE+0x88c bit 26 and FE+0x884 bit 0; exit reverses those bits and has a conditional additional FE operation outside the current resource. Mode transition ownership remains unqualified. Private ROM audit digest bfccc493068ba3d2d7ea7483a4d55f59666350928fac162e29e75fa9968cbc4b; no ROM bytes or disassembly published.

The standalone vendor-phy-oracle-pbus reference adds two read-only snapshots around the official clear routine. Both 14-word snapshots were stable with RF powered. All observed fields started zero; four fields, selectors 2/3 banks 1/2, became 0x100; others remained zero. This corrects the shorthand 'clear': eight commands write zero and four write 0x100. Raw words changed only at 0x884 (5ffa0000 -> 5ffb400c), 0x898 (0 -> 00000100), and 0x89c (0 -> 04020100). The six configuration words and mode/status words 0x88c/0x890 remained identical. All thirteen official calibration stages through RFPLL passed. This proves observation of expected vendor post-state, not independent inverse or exclusive ownership. A command latch is not a target readback.

Next: extend the exact owned FE range for the five readback words (up to 0x8a8 exclusive) and the existing mode word, qualify Linux powered pre-state without commands; then design a bounded PBUS-only transaction using the read mapping and separate mode ownership, with conditional work-mode branch excluded unless independently owned. Do not write to aliased targets based on an assumed independent readback. Do not yet reproduce shared REGI2C timing changes or claim RFPLL under Linux. No upstream PR for the experimental radio changes.

Vendor reference full 16 MiB rollback digest PASS, restored Linux runtime PASS, UART free, FINAL_STATUS=0. Session SHA256 f505c0b4e63fdf86f130c588feee8ce050438227e737d34e37f36b40f933677f; oracle 7cf341f17e41760a775064a4ef2437b00d88490ad4710d0f2191851994102a8e; restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c. Both benches left the original Linux flash restored. The previous Codex invocation timed out with status 124; independent build and model validation supersede that incomplete invocation.
