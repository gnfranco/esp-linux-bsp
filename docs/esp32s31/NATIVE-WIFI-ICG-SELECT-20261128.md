# S31 Wi-Fi physical ICG selector transition (2026-11-28)

Continuation of NATIVE-WIFI-ICG-PHYSICAL-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
3b8a141f733a9337ea6f74b668c76ab5a9f12dbf.
Full incremental XIP kernel and DTB build status 0, no warnings
or errors; checkpatch 0 errors/warnings. Common DT disabled.

## Scope and implementation

Pinned ESP-IDF fff9895c82d744c7237be8847347bdd1b07c6643:
pmu_init.c pmu_hp_system_init calls pmu_ll_hp_set_icg_modem
and then immediate update of modem code and ICG switch.
PMU register header confirms HP_ACTIVE_ICG_MODEM 0x014
bits31:30, IMM_MODEM_ICG 0x104 WT bit31 and IMM_SLEEP_SYSCLK
0x0f8 WT bit28. CLK_STATE0 0x1c8 actual code bits22:21 and
switch bit20. pmu_types.h defines ACTIVE code 2.
WT commands are single-bit writes, not read-modify-write.
The switch register shares other WT command fields, not touched.

Opt-in esp,modem-icg-select-bench in addition to prior ICG
property. Requires system_state==SYSTEM_SCHEDULING, hence no
live rebind selection experiment. Requires previously qualified
baseline, masked IRQs and force policy. Acquires ICG map lease,
checks exact values, sets active config 0x80000000, triggers
the two SDK-documented commands, polls actual code for up to
10 ms. Restores config and triggers commands before releasing
maps. On uncertain selector restoration, retains maps and latches
fault until reboot, no retry. Exact baseline and readback
tested, not a generic PMU ownership protocol; firmware writer
exclusion remains unproven. No physical injected faults.
No PLL, module clock gate, reset, PHY or IRQ-enable writes.

## Build and physical test

Private wifi-icg-select-01; XIP 4310796 bytes SHA256
249522086b39a5af4e1105a04ba4077d462f0c26acaa0b587bb319f9570a1557.
DTB 11218 bytes SHA256
ac521bb806aabcca9308a3adb9dc486d8c1ec1a6686b5ff296c43ebf89bb173c.
Delta against previous physical ICG image 50562 bytes SHA256
bb40704eb03d9befae0a7339c3c0bab62e46e81709e534b306898b0113dd10b7.
Verified on Orion. Only new DT property relative to prior
qualified ICG bench overlay. Existing exact rollback spans
DTB 12288 and XIP 4313088 verified before programming;
five original slots verified, candidate write/verify passed.

Actual boot log:
- MAC120 virq14 slot20, PWR122 virq15 slot21, physically masked.
- active_cfg=00000000 selected=0 switch=0.
- maps held sys=64606000 lp=66660000.
- selected cfg=80000000 code=2 switch=1.
- selector restored cfg=00000000 code=0 switch=0.
- maps restored sys=00000000 lp=00000000.
Other checked modem gate registers unchanged.
One acquisition/selection/restore during one boot. Idle IRQ
counts zero; Linux RV32 6.18 CramFS, both harts, eth0 present,
USB device list observed. Not a data transfer or full regression.
No runtime rebind by design. Candidate status 0, marker
S31_WIFI_ICG_SELECT_BENCH_PASS, zero screened kernel faults.

## Next gate: modem PLL source

HP MODEM_CONF offset 0x1e0 has PLL gate bit4 and source mux
bit3; SDK HAL uses 0x3d/0x25. Preserve other fields, do not
copy full register values. Linux clk-esp32s31.c derives EMAC
reference from MPLL and registers firmware-derived PLL roots;
do not change PLL global power, dividers or analog settings.
PMU CLK_STATE3 observed 0xffff0000 earlier; the four-bit
stable/power/global gate groups need mapping before claiming
individual PLL lock. Qualify a bounded modem-only source gate
lease, readbacks and shared peripheral regression before
enabling Wi-Fi/FE clocks. No PHY initialization or RF yet.

## Rollback and evidence

Exact original DTB/XIP erase spans and all five original flash
components verified after rollback. First runtime probe timed out
at console, session status 97; preserved raw UART. Second explicit
RTS reset (no additional flash write) confirmed original Linux,
both harts online and eth0, status 0, zero screened fault records.
UART free. Do not equate candidate PASS with first rollback probe
success. Raw captures retained on Orion, summary archive copied
and SHA256 manifest verified on linvora-dev in wifi-icg-select-01.
Archive 21167 bytes SHA256
75b5063bc2230fbd50c55594ae6da6adf9a7896fdd0a47110d49d8289092d90d.
Candidate UART 45318 bytes SHA256
e7571be0d5bba06b7a3d7c42778bd14500895c2dfacfe93f9f9f3028255271b8;
first restored capture 15329 bytes SHA256
1dbb86e73748907197356e027d23ac437718e8efe32b4d9c09d18a143a357a62;
second restored 25728 bytes SHA256
f07a215a96b08406e4ba5f37ed1202d2b494b93787e33b94f9abd8da124f74c0.
No raw logs or vendor code published. No upstream PR yet.
