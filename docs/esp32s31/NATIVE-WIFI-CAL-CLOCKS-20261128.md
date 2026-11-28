# S31 shared PHY calibration clock experiment (2026-11-28)

Continuation of NATIVE-WIFI-FE-GATES-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
9fa7c1fa40ff32638941a3d1bd93c0495a80adfc (image source);
2962fdc95e45 (host selftest only, published afterwards).

## Pinned source contract

ESP-IDF fff9895c82d744c7237be8847347bdd1b07c6643,
modem_clock_impl.c PHY_CALIBRATION_CLOCK_DEPS combines
Wi-Fi and BT/802154 calibration dependencies. BT_I154_COMMON_BB
enables CLK_CONF1 bit17; BT_APB enables bit16 plus MODEM_SEC_APB
CLK_CONF bit28. Neither protocol MAC nor security engines enabled.
PHY_INIT_MODEM_CLOCK_REQUIRED_BITS 0x38e5ff is only the BB/FE
subset. Analog I2C root gate was already set (LP CLK_CONF bit2),
preserved; not proof of valid analog transaction or ownership.

The SDK's BT and IEEE802154 ICG default maps use ACTIVE only (4).
HAL IEEE802154 setter updates both BT and ZB maps; add bits18/10
to the existing 0x64606000 SYS map, yielding 0x64646400.
LP map unchanged 0x66660000. Generic ICG model allowlist enlarged
only by those two bits. Runtime backend allows the extra bits
only with new esp,modem-cal-clock-bench opt-in, requiring FE/SAR/
BB/PLL/ICG opt-ins, boot only. Existing experimental DT unchanged.

## Implementation and test model

Nested inside full FE lease, preserve exact prior SAR baseline.
Stage BTBB then BT_APB then security APB, verify both clock words,
ICG/PLL/PMU/IRQ policy, no reset, SAR state before/after each
write and reverse restore. On uncertainty latch fault and retain
prerequisites until reboot. No shared analog power, I2C, PLL root,
MAC, PHY or RF writes. No concurrent firmware exclusion proven.
Expected CLK_CONF/CLK_CONF1 held:
00201002/003ae5ff, 00201002/003be5ff, 10201002/003be5ff.
Restore reverse to 00201002/0038e5ff before FE/BB/PLL/ICG release.
SAR reads unchanged, each observation double-sampled; print
baseline/restored words and total successful observations only
to avoid previous dmesg truncation. Expected count 40
(27 prior + 13 calibration checks), not 40 independent cycles.

First build failed on incorrect request field name mask (bits is
correct); fixed, full xipImage/dtbs build status0, no warnings or
errors, checkpatch 0/0. Host selftest updated for new allowlist,
normal and ASan/UBSan PASS: legacy cases, expanded map acquisition/
reverse restore, partial write failure, rejection of BT MODEM
state. No physical fault injection.

## Build artifacts

Private wifi-cal-clock-bench-01, XIP 4314892 bytes SHA256
362dfacedca5be8a15c63ae361b549ce18a1a9792bea18e6f04214408e117839.
DTB 11490 bytes SHA256
75fb2f7620b217c0ddf60a2cab47f05d2a92aa3b76bb39bd514eec940f04cd9c.
Delta against FE image 53156 bytes SHA256
e1798f016657746b56919a1f2653e83605ac60f410260447adada97c2ce66912.
Reconstructed and verified on Orion; one new DT opt-in property.
Exact original backup spans DTB 12288 / XIP 4317184 cover image.

## Physical result

Original five flash components and exact erase spans verified,
candidate programmed and independently verified. One boot:
ICG SYS=0x64646400 LP=0x66660000, selector ACTIVE, PLL source
0x3d, BB reset/0x5ff, FE 0x38e5ff, three calibration gates
as expected. All gate words, source and ICG restored in reverse.
40 SAR double-sampled comparisons succeeded; baseline/restored
registers unchanged, no observed activity. Both physical IRQs
masked, counts zero initially and after idle; driver bound,
RV32 Linux 6.18 CramFS, both harts online, eth0 present,
USB devices enumerated. No actual traffic or RF/PHY execution.
S31_WIFI_CAL_CLOCK_BENCH_PASS, status 0, no screened faults.
Previous FE live capture limitation resolved in this candidate.
Exact two erase spans and all five original slots verified after
rollback; explicit reset restored original runtime, both harts,
eth0; UART free, FINAL_STATUS=0. No upstream PR.
Private evidence archive 22297 bytes SHA256
 a5b7cc04906ab125294893f1340e64a57cde993d41c769e627387fb8b2cd2e9b
replicated and manifest-verified in wifi-cal-clock-bench-01.
Raw UART retained on Orion s31-wifi-cal-clock-bench-20261128:
candidate 54149 bytes SHA256
b2b5aed380ba7e598c06f34e37a5a88018e5ade24ace936565289abbfe94dd91;
restored 25763 bytes SHA256
03275fd606698c09f96786375ea7d4ef2698104235e2bf3807a60fac7e02f0dd.
Selftest log SHA256
dc9347a0917c3768dbc602bf41e8cfb7af6101aac7fbd3f146dcb2c543b8dd21.
No raw logs or vendor code published.

## Next step

Qualify analog I2C controller identity, BUSY/readback, source
and reset policy, distinguish MODEM I2C master from LP I2C
analog master; do not infer identical register layout from base
address alone. Preserve existing clock enable and ownership.
Then establish calibration entry ABI, storage, analog transaction
serialization and shutdown. Clock readback is not proof of
analog PLL lock or RF function; MAC/DMA/interrupt dispatch remain
separate prerequisites before a scan.
