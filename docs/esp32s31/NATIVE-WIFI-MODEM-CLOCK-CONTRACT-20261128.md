# ESP32-S31 first Wi-Fi init and calibration clock contract

Offline source review, 2026-11-28. Continuation of
NATIVE-WIFI-IRQ-RESERVATION-20261128.md. Pinned ESP-IDF commit
fff9895c82d744c7237be8847347bdd1b07c6643. The audit is offline;
passing it does not authorize hardware access.

## Source and register facts

New private phy-register-sources-03/sources.tsv, SHA256
6b97ec7f28facc949e317f959641d4de8c31c5648e27b258e262ee1f6069ff61
(10 official Git blob and SHA256 verified inputs).
New phy-analog-sources-04/sources.tsv SHA256
3cb7ca5c721c12f7791dfa237e2481851342c49ee35c6bed3681249df4d262d2
(4 verified inputs). Prior pinned PHY dependency header also checked.
Reproduce experiments/s31-native-radio/wifi-modem-clock-audit.py;
15-file audit PASS, private wifi-clock-snapshot-01/register-audit-final.log
SHA256 3f7e47fdf02af0488450c471e8a0a2cf9840ec6bca1383517dcb4d7aebbc97bc.
Astra read the sources but reached timeout 124 before completing
its report; supervisor implemented and ran the audit and diagnostic.
Older wifi-phy-resource-audit.py pins a historical DTS, not current HEAD;
do not change its hash to hide that difference.

S31 caps: independent modem clock and PHY calibration clocks;
Wi-Fi, BT and IEEE802154 supported; modem power domain supported;
SOC_PM_MODEM_PD_BY_SW not defined by the pinned S31 caps.
Exact SDK config-dependent branches still need verification.

| Block | Base | Register | Verified fields |
|---|---|---|---|
| HP_SYS_CLKRST | 0x20587000 | 0x040 MODEM_CTRL0 | bus gate bit 0 |
| HP_SYS_CLKRST | 0x20587000 | 0x1e0 MODEM_CONF | APB0 reset1 source gate2 select3 PLL4 XTAL5 |
| MODEM_SYSCON | 0x20109c00 | 0x14 CLK_CONF1 | BB group mask 0x17b, 44M bit2, 80X1 bit7, MAC9, APB10 |
| MODEM_SYSCON | 0x20109c00 | 0x14 CLK_CONF1 | FE common bits13,15; private bits14,19,20,21 |
| MODEM_SYSCON | 0x20109c00 | 0x14 CLK_CONF1 | BT APB16, BTBB17 |
| MODEM_SYSCON | 0x20109c00 | 0x04 CLK_CONF | modem security APB28 (different register) |
| MODEM_SYSCON | 0x20109c00 | 0x10 MODEM_RST_CONF | BB8 and MAC9 reset strobes |
| MODEM_LPCON | 0x2010f000 | 0x18 CLK_CONF | WiFiPWR0 COEX1 analog-I2C master2 |
| MODEM_LPCON | 0x2010f000 | 0x24 RST_CONF | shared reset strobes; not touched |

Other base addresses: Wi-Fi MAC 0x20104000, BB 0x20107000,
FE 0x20100000, analog I2C modem 0x2010f800, LP analog I2C
0x20813000 (distinct address). No claim of access permission
or aperture size from base alone.

The IDF HAL uses full MODEM_CONF writes 0x3d/0x25 (source
select and PLL bits change; APB/source/XTAL remain on).
Do not replay these full-register values in Linux. The IDF
LL enables bus gate through MODEM_CTRL0. The BB reset pulse
precedes the BB gate change; MAC reset is a separate pulse
under the IDF critical section. Neither is a plain clock gate.
The IDF FE common/private HAL functions only enable on true,
not symmetric disable; do not infer gates can be shut off safely.

PHY_INIT_MODEM_CLOCK_REQUIRED_BITS = 0x38e5ff, matching FE
0x38e000 plus Wi-Fi calibration BB/APB 0x5ff. This mask alone
does not cover all dependencies: separate BTBB/BT APB and modem
security APB required by calibration, COEX, analog I2C, PLL, ICG
power-state and WiFiPWR clocks must be considered separately.
Root analog I2C master gating is enabled on S31, LL writes
MODEM_LPCON.CLK_CONF bit2; IDF manages a shared atomic refcount
for analog operations including PHY/PLL/RNG/ADC. No independent
runtime owner may reset or disable it. PHY init also conditionally
calls phy_bbpll_en_usb(true); USB PLL sharing must be investigated.
No evidence yet that modem bus windows are safe to read before
clock and power prerequisites are met.

## Linux read-only increment

Kernel branch experiment/s31-native-wifi-irq-broker commit
c002bdb8a4d23ca114b2bddda2d078fa6e1d060a. Optional experimental
esp,modem-hp-clkrst phandle, checked compatible, base and register
span, obtains existing HP syscon regmap used by Linux clock/reset
providers. Reads only offsets 0x040 and 0x1e0, logs decoded fields.
No raw register writes, no modem aperture accesses, no PHY or
RF operation, no userspace interface. MFD_SYSCON dependency added.
Common DT unchanged/disabled. The regmap reads are distinct
transactions, not an atomic global snapshot. No ownership claim.

Checkpatch zero errors/warnings. Initial Kbuild caught format
warning; cast corrected and final full Kbuild xipImage dtbs status 0,
no warning/error lines. Kernel size 4302604 SHA256
63d05b3211c81829dce62c27c737600abbfa15d476f7120bf0d64711ea4cbc02.
Bench overlay adds only wifi-irq node with HP syscon phandle to
previously qualified board-can-selftest.dtb, preserving MTD rootfs.
DTB size 11032 SHA256
3c54b5c5af07b37ce6cbb73d20aa46ecee3fd191b9230946f0686474b6a27fba.
Delta 55411 bytes SHA256
cfd7b560ae7156bcd010d760e8bf3fa830c4fdf1962486b6b2cf81b420119187;
verified exact reconstruction and DTB on Orion.

## Next ownership gate

Use kernel CCF/regmap shared ownership for clocks, independent
reset-controller semantics for pulses; maintain baseline state
and rollback on failures. Do not blanket-enable modem or copy
power/PLL register writes. Verify accessible modem bus windows,
clock source selection/PLL lock, ICG, PMU, shared ADC/USB and
analog I2C before enabling resources. IRQ group dispatch,
peripheral ACK/deassertion and DMA resource ownership remain
unqualified. No first scan or PHY init authorized by this audit.

## Physical snapshot result

Orion bench s31-wifi-clock-snapshot-20261128. Original five flash
components and exact spans verified before candidate write; candidate
DTB and XIP verified. Explicit RTS reset before UART capture.
Driver bound on Linux RV32 6.18 with both harts and read-only CramFS.
Observed HP MODEM_CTRL0 bus gate=1, MODEM_CONF low six bits=0x25:
APB=1, reset=0, source_gate=1, source_sel=0, PLL gate=0, XTAL=1.
This matches HAL's source-gate-disabled (PLL path disabled) encoding;
not evidence of analog PLL power or lock. Values stable across boot
probe, idle observation, and one unbind/rebind with fresh log entry.
MAC 120 virq14 slot20, PWR122 virq15 slot21 remained physically
masked, no IRQ count increment. One boot, one rebind, not a
multi-boot qualification. Marker S31_WIFI_CLOCK_SNAPSHOT_BENCH_PASS.
No register writes, PHY calibration, RF transmission, or modem-window
access. Zero matched kernel fault records in screened log.

Rollback verified exact DTB/XIP erase spans and all five original
components; explicit RTS reset confirmed original runtime, both harts,
eth0, no screened faults, UART free, FINAL_STATUS=0.
Evidence archive 20078 bytes SHA256
30475825116dd97d0df2013314f78e96e60a288d5da94f2a7dce180a3f01dc0f
replicated and manifest-verified in private wifi-clock-snapshot-01.
Raw UART remains on Orion, candidate 57780 bytes SHA256
6f9685ed9a5137779bfdb6d46b765343053f44f691acd8fb1aeb4777b4b885b8;
restored 25762 bytes SHA256
2705bdbf6948216cd20d5b918bccbeb92bcd35510a39fa7f5811d0669a2d8ae2.

Next narrow increment: qualify modem syscon/lpcon read-only access
under observed HP bus/APB gates and separately established PMU state,
then design explicit PLL-source/clock lease preserving shared users.
Do not infer access safety solely from HP gate bits. No upstream PR.
