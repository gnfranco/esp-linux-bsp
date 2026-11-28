# S31 Wi-Fi front-end gate experiment (2026-11-28)

Continuation of NATIVE-WIFI-SAR-SNAPSHOT-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
25092b20e2d4479241ef89cf7e05bbcbddb1c888.

## Scope

Prior physical SAR capture qualified read access and stable baseline
across the BB lease: LP ADC_CTRL 0x40000004, DATE 0x02508220,
CTRL0/1 0x0003c000, CTRL2 0x0000a000, threshold/interrupt/raw
zero, DMA_CONF 0xff (transfer disabled), REF_CONTROL and sample
data zero. No observed conversion activity. Force bits zero
mean FSM-controlled, not physical proof of power down or idle.

Opt-in esp,modem-fe-bench requires SAR/BB/PLL/ICG experiments,
SYSTEM_SCHEDULING, CONFIG_IIO disabled, exact prior SAR baseline,
BB CLK_CONF1=0x5ff and all reset bits zero. Existing Linux named
resource claims and mutex, masked MAC/PWR IRQs; no generic
firmware writer exclusion. No ADC conversion, SAR power write,
analog I2C access, PHY call, MAC gate, RF command or extra reset.

Pinned HAL modem_clock_hal_enable_modem_common_fe_clock enables
FE_APB bit15, FE_80M bit13; private function enables FE_160M
bit14, FE_DAC bit21, FE_PWDET_ADC bit19, FE_ADC bit20 in that
order. Common mask 0xa000, private 0x384000. The SDK does not
symmetrically disable these clocks. This is a bounded laboratory
test of restoring only newly added gates before any PHY/ADC
execution, not a shutdown contract for an initialized radio.

Capture SAR before/after each of six writes and six reverse
restores, checking exact prior values including clock config,
IRQ raw and data. Each capture samples twice. Verify reset,
ICG/PLL/PMU/IRQ policy and CLK_CONF1 before/after each step.
On SAR drift, unexpected unrelated changes or uncertain rollback,
latch fault and retain prerequisites until reboot; do not
unconditionally gate active or unqualified resources.
Expected held 0x85ff, 0xa5ff, 0xe5ff, 0x20e5ff, 0x28e5ff,
0x38e5ff. Restore reverse to 0x5ff then existing BB/PLL/ICG
release. No physical fault injection or frequency measurement.

## Artifacts

Full xipImage/dtbs build status 0, no warning/error lines,
checkpatch 0/0. Common DT remains disabled. Private wifi-fe-bench-01
XIP 4314892 bytes SHA256
0cdc52a71ef0ce84f417719096c5bb892e8f2ecadf0ca92a76c70a68de05b5ce.
DTB 11452 bytes SHA256
6096632a384df11d9ef657a39bc54c62c40d9e6b6cc09eb0611e2d84bab01839.
BSDIFF40 against previous SAR image 62287 bytes SHA256
581f42adcce830b5c02f8565f68a6092efd787f23ca8e128ac9cedfc1dbb9312.
One opt-in property added to prior DTB; reconstructed and hash
verified on Orion. Existing exact rollback spans DTB 12288 and
XIP 4317184 bytes cover candidate.

## Physical result and rollback

Original five flash components and exact erase spans verified,
candidate write/verification passed. Original boot UART contains
117 unique driver records: MAC120/PWR122 physically masked,
ICG ACTIVE and PLL consumer source selected, BB reset and
0x5ff gates acquired, FE held 0x85ff, 0xa5ff, 0xe5ff, 0x20e5ff,
0x28e5ff, 0x38e5ff. Reverse FE release to 0x5ff, then BB gates,
PLL source, selector and ICG maps restored. 27 SAR observation
points (two samples each) with all selected words identical to
prior baseline. No observed conversion activity. Linux RV32
6.18 CramFS, both harts, driver bound; /proc/interrupts showed
MAC120/PWR122 counts 0/0. One boot, one FE lease, not 27 cycles.
Live harness returned 1 because dmesg output lacked early mask
records, consistent with truncated buffer and interleaved USB
kernel console output. No full candidate PASS claimed: idle
and final candidate post-profile checks not executed. The
private verify-fe-capture.py extracts the first complete
original boot transaction (not duplicated/interleaved dmesg),
reuses the probe's verification function and checks the captured
runtime profile/IRQ counts. S31_WIFI_FE_CAPTURE_VERIFIED 117
on Orion and again on VPS. No screened kernel faults in captured
logs. No clock frequency/analog RF measurement or PHY execution.
Exact two erase spans and all five original flash components
verified after rollback. Explicit reset confirmed original runtime,
eth0 and both harts, zero screened faults, UART free.
Session FINAL_STATUS=1 retained (harness failure), not relabeled.
Private evidence archive 32342 bytes SHA256
2db53debf893231ccdd23f1f24c591bd7f580c238be44a9ccb7b9b5659fc1e97
replicated and manifest-verified in wifi-fe-bench-01. Candidate UART
46145 bytes SHA256
97a7e5276b7a6be01b83e8372748d25eb9343a9555c35e03edd80132f570d283
on both hosts. Restored UART 25770 bytes SHA256
b9965ae39c4761e7c7d2b18781c78ffb923712882ea57c9ccb4cc855ff346c50
retained on Orion s31-wifi-fe-bench-20261128. No raw logs or vendor
code published. No upstream PR.

## Next increment

Fix live log capture (larger dmesg buffer, wait for enumeration,
separate original UART boot records from repeated dmesg); reduce
verbose SAR per-snapshot log volume. Qualify remaining calibration
BT/802154 shared BB/APB and their ICG state map, analog I2C owner,
PHY calibration ABI/storage, and explicit shutdown before executing
vendor PHY. Wi-Fi MAC clock/reset, coex, interrupt dispatch, DMA
and OSI completeness remain independent gates. Readback of 0x38e5ff
qualifies the Wi-Fi BB/FE gate subset only, not PHY calibration.
