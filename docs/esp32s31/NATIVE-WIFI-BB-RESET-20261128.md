# S31 Wi-Fi baseband reset and clock group (2026-11-28)

Continuation of NATIVE-WIFI-GATE-LEASE-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
5324f408807d1534c49b1bdd4875fd6590dc0bcc.

## Implementation and limitations

Pinned ESP-IDF commit fff9895c82d744c7237be8847347bdd1b07c6643:
modem_syscon_ll_reset_wifibb asserts then deasserts RST_WIFIBB,
MODEM_RST_CONF offset 0x10 bit8. modem_syscon_ll_clk_wifibb_configure
updates mask 0x17b and modem_clock_wifi_bb_configure pulses reset
before enabling this group. Independent gates APB, BB44 and BB80X1
previously qualified. Opt-in esp,modem-bb-bench adds the main group
after APB and before the independent BB clocks, boot only.
Requires exact reset word zero, previously qualified ICG/PLL policy,
masked IRQs, and exact gate baseline. Assert 0x100, read back, then
deassert and read back 0. No other reset bits written; no MAC/FE/BT
or analog reset. Check reset deasserted before and after each gate
update including rollback. Require correct readbacks and restore
gates in reverse order before PLL/ICG. Any uncertain restore latches
fault and retains prerequisites. A peripheral reset is irreversible
with respect to internal state; reset-register restoration is not
restoration of previous BB contents. No vendor/PHY execution, no
RF, no production ownership or physical fault injection.

Expected CLK_CONF1 sequence 0x400 -> 0x57b -> 0x57f -> 0x5ff,
reverse 0x57f -> 0x57b -> 0x400 -> 0. Final full Kbuild status 0,
no warning/error lines, checkpatch 0/0. Common DT disabled.

## FE shared resource audit

Five additional official sources fetched and verified against pinned
Git blob IDs and SHA256; private phy-fe-sources-07/sources.tsv
SHA256 67ff12466c81367983075d799ef8b64f92e54e54bed712ba75939a14766aa7ab.
S31 sar_periph_ctrl.c shares SAR power reference count for PWDET,
ADC oneshot and ADC continuous, calls regi2c_saradc_enable/disable,
sets POWER_ON on first acquire and POWER_FSM on final release under
rtc_spinlock. ADC reset is separate PERIPH_RCC_ATOMIC operation.
ADC oneshot/continuous drivers call these power functions.
adc_ll.h also performs analog SAR I2C register writes. The modem
clock implementation separately defines MODEM_ADC_COMMON_FE
dependencies with SOC_PLL_SOURCE_CG, while PHY needs common/private
FE and analog I2C. HAL common/private FE functions only enable on true,
not symmetric disable. Linux bench config has no IIO/ADC driver and
generic HW_RANDOM enabled; that does not prove analog quiescence or
exclude firmware writers. No FE writes in this candidate. Next
qualify SAR/PWDET state and ownership, explicitly avoid disabling
preexisting analog I2C gate. FE masks 0xa000 common, 0x384000 private
remain planned. Calibration additionally needs BT/802154 clocks.

## Artifacts

Private wifi-bb-bench-01. XIP 4314892 bytes SHA256
561067f5ab5af9b7fb897a4d33bba58d95eb4bd8b8616e7797ebf1c7658b700f.
DTB 11314 bytes SHA256
011cf377601018fa7d58596db6ad33704bd10216ea0430b1ae239c409f27901e.
Delta against previous gate image 84513 bytes SHA256
802f0244e983b2fdf7cd9c69f96307ab6d41d50fea81619c9f801f92f01314c4.
Verified reconstruction. One opt-in DT property.
Extra sector 0x91d000 read twice identical, SHA256
f47a8ec3e9aff2318d896942282ad4fe37d6391c82914f54a5da8a37de1300c6.
Extended XIP erase-span backup 4317184 bytes SHA256
e284290e45368c8f261d93b3cb4cfbcdc3d35ffde726a8120ef5fb236714c788.
DTB span unchanged 12288 bytes. No upstream PR.

## Physical result and rollback

Original five flash components and exact erase spans verified,
candidate XIP and DTB verified. Actual boot: MAC120/PWR122
physically masked, ICG ACTIVE, HP MODEM_CONF=0x3d. APB 0x400,
BB reset asserted 0x100 and restored 0, then CLK_CONF1 values
0x57b, 0x57f, 0x5ff. Reverse restore 0x57f, 0x57b, 0x400, 0;
PLL, selector and ICG maps restored. One boot, one pulse and
one gate sequence, sampled twice by the harness. No unexpected
IRQ delivery. RV32 Linux 6.18 CramFS, both harts, eth0 present,
USB devices listed. No clock frequency or traffic measurements.
S31_WIFI_BB_BENCH_PASS, candidate status 0, no screened faults.
Exact two erase spans and all five original slots verified after
rollback. Original runtime, both harts and eth0 confirmed by
explicit reset. UART free; FINAL_STATUS=0.
Evidence archive 20781 bytes SHA256
96c45dfc364c186eac99999b804a0662c73b6514013c5483031463556a9a822e
replicated and manifest-verified in private wifi-bb-bench-01.
Raw UART retained on Orion s31-wifi-bb-bench-20261128:
candidate 47916 bytes SHA256
26ad85bb4a9e27dcd5bc0386147693f2a516f7f3f72cd3186654fb807ff8a61b;
restored 25778 bytes SHA256
091c123a7e8318eab54b3bf14c131070f9e76dd4634866db6bb6ad88617e33d3.
No raw logs or vendor code published.

## SAR next-step evidence

Four additional pinned official files verified: private
phy-sar-sources-08/sources.tsv SHA256
394709f86a835d51a5a19c047f62a11de2269bb4669b239b7b10c6c823a496f7;
phy-adc-register-sources-09/sources.tsv SHA256
e852f84397a8550d6ad0bba74c160d4aa31b279d5d08ad68969832b2a8d0b12c.
Offline experiments/s31-native-radio/wifi-fe-sar-audit.py passed
nine-source integrity and semantic checks; private fe-sar-audit.log
SHA256 90e49ee08014d390d4e86bace5a77bc67fe76976b09f963eac4456df4ea2d392.
ADC base 0x20815000 (prior pinned reg_base.h), CTRL0/1 0x0/0x4
force fields bits27:26 (0 FSM, 2 forced down, 3 forced up),
continuous enable bit25, trigger start bit1, DATE 0x3fc.
Next: qualify ADC aperture accessibility and identity, read only
configuration, power/clock ownership and actual idle evidence.
A zero force policy only means FSM-controlled, not powered down or
idle. Do not equate missing Linux ADC driver with physical quiescence.
No FE writes or PHY calibration in this increment.
