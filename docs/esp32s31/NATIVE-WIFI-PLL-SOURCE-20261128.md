# S31 Wi-Fi modem PLL source lease (2026-11-28)

Continuation of NATIVE-WIFI-ICG-SELECT-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
2c4a0cca589324f94af486a09769a9d1be94e882.

## Implementation and scope

The pinned ESP-IDF HAL modem_clock_hal_enable_soc_pll_source_cg
writes 0x3d/0x25 to HP MODEM_CONF. The pinned register header
identifies mux bit3 and PLL consumer gate bit4. The experimental
Linux lease uses only regmap_update_bits mask 0x18 on the existing
HP syscon. No global PLL power, analog setting, divider, reset or
module gate writes. Linux clk-esp32s31.c derives Ethernet reference
from MPLL and treats PLL roots as firmware-configured. Do not
reconfigure shared PLLs.

Opt-in esp,modem-pll-bench requires prior ICG selection experiment.
Boot-only, inside acquired ICG maps and verified ACTIVE selector,
with both physical radio IRQs masked. Requires aggregate PMU
CLK_STATE3=0xffff0000, previously observed baseline. This is
a four-group status word, not independent proof of a particular
analog PLL lock or frequency. Confirm full HP register and
other gate fields, silicon IDs, ICG maps and PMU state after
update, then restore owned bits before restoring ICG selector/maps.
Attempt restore even on reported write failure; if unrelated
register bits drift, do not overwrite them. An uncertain restore
latches fault and retains ICG policy; reboot required.
No production clock-provider ownership, no exclusion of arbitrary
firmware writers, no physical fault injection.

First build failed because local variable 'current' collides with
kernel macro; renamed and added selector consistency checks.
Final full xipImage/dtbs build status 0, no warning/error lines;
checkpatch 0 errors/warnings. Common DT remains disabled.

Private wifi-pll-bench-01 artifact manifest:
XIP 4310796 bytes SHA256
c8b7023282135ee7c3ee6daebe656cc3008e67cab50b6a2060fccb4e7027dda5.
DTB 11250 bytes SHA256
064c7b354893b521f2201fdc244f10e76886c1b88733857f3e31c56e7905dc41.
BSDIFF40 against previous ICG selection image 55380 bytes SHA256
34242a659ee1333787152c5ced7fa4a7ea89f46e1658700ef2c3b309f099f5b8.
Verified reconstruction on Orion. Only new opt-in property
relative to previous board bench DTB. Existing erase spans DTB
12288/XIP 4313088 bytes cover candidate.

## Next gate dependencies

Pinned modem_clock_impl.c WIFI_CLOCK_DEPS: MAC, APB, BB, BB44M,
COEX, BB80X1, SOC_PLL_SOURCE_CG. The PHY calibration dependency
header requires CLK_CONF1 mask 0x38e5ff: Wi-Fi calibration BB/APB
0x5ff plus FE common/private 0x38e000. Actual Wi-Fi MAC gate
bit9 is separate. BT/802154 calibration dependencies add BTBB,
BT APB and separate security APB. Do not treat 0x38e5ff as
complete calibration clock configuration.

The SDK's BB path pulses reset bit8 before setting BB clocks
0x17b, MAC reset bit9 separate; these are not ordinary gates.
FE common/private HAL functions only enable on true; no symmetric
disable in SDK. Qualify explicit rollback and shared ADC/USB users.
Analog I2C root bit2 was already enabled (preserve it).
Use exact pinned register masks and sequenced acquisitions,
do not blanket-enable clocks or execute vendor PHY before the
resource/lifetime prerequisites are satisfied.

## Physical result and rollback

Original five flash components and exact erase spans verified,
candidate XIP and DTB programmed and independently verified.
Actual UART boot sequence: both MAC120/PWR122 physically masked,
ICG maps acquired, selector code2 switch1, HP MODEM_CONF
0000003d and PMU CLK_STATE3 ffff0000; restored MODEM_CONF
00000025 with same PMU state, selector code0 switch0 and both
maps zero. One boot, one source lease (two log observations,
not two acquisitions). Other checked gate registers and silicon
IDs unchanged. No unexpected IRQ delivery, Linux RV32 6.18
CramFS, both harts, eth0 present, USB devices enumerated.
No Ethernet traffic test or USB transfer; no analog frequency
measurement or independent PLL lock proof. No PHY/RF execution.
S31_WIFI_PLL_BENCH_PASS, candidate status 0, no screened faults.
Restored exact DTB/XIP erase spans and all five original slots,
explicit RTS reset confirmed original runtime, both harts and
eth0; no screened faults. UART free, FINAL_STATUS=0.
Evidence archive 20333 bytes SHA256
 db43b63b2aac9ad4b91a81aba6d4a8f6a29cbd5e6476848de8e700523d8a5ef6
replicated and manifest-verified in private wifi-pll-bench-01.
Raw UART retained on Orion s31-wifi-pll-bench-20261128:
candidate 45932 bytes SHA256
404f48321b5c23736d47f4976d8740e23c1018b1ae0f53619a5ff009d65ba5ee;
restored 25777 bytes SHA256
8789d68d0d910c9788210c9cde8cc0209515b5301cce1ddb5a8048f7a3db47bc.
No raw logs or vendor code published. No upstream PR yet.
