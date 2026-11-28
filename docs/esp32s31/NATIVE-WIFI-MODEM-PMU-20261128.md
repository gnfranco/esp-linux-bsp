# S31 modem PMU and internal register access qualification (2026-11-28)

Continuation of NATIVE-WIFI-MODEM-CLOCK-CONTRACT-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
79d88876d163784ede37609282e7dcbc3cbe63eb.
No radio clocks enabled, no RF, no calibration and no vendor execution.

## Pinned source audit

Eight official files from ESP-IDF commit
fff9895c82d744c7237be8847347bdd1b07c6643, Git blob and SHA256
verified. Private phy-pmu-sources-05/sources.tsv SHA256
d275f7f9e17cb6d88a1bff5256d5a4a9b6b1e9e9fbfc496b5253b8a9b8a043ed.
Existing pinned SoC base header also verified. Run
experiments/s31-native-radio/wifi-modem-pmu-audit.py.
Nine-file audit PASS, private wifi-pmu-snapshot-01/pmu-audit.log
SHA256 4c60c6dca9ae912f96e3959ccde65f5b954436e8e4a8126e8916c31fa3965835.

PMU base 0x20704000; offsets 0x000 active digital power,
0x128 modem power domain control, 0x134 modem top domain control,
0x1c0 main state, 0x1c4 power FSM state, 0x1c8 and 0x1d4 clock state.
Force policy bits 0 reset, 1 isolate, 2 power up, 3 no reset,
4 no isolation, 5 power down. Active config PD bits 27 and 30.
0x1c is the explicit force-PU/no-reset/no-isolate policy, not rail
telemetry. IDF pmu_init normally clears force bits; do not infer
IDF initialization has run. PMU state encodings and individual
PLL status bit meanings still require qualification.

## Diagnostic implementation

Initial narrow read-only BusyBox devmem diagnostic on original
lab image returned all zeros, including the two previously nonzero
HP clock registers. Discard these as unreliable for hardware state;
cause not established. No modem aperture accesses followed.
Original runtime remained operational. Private devmem-probe.log.

New optional bench-only resources on wifi-irq node: PMU
0x20704000/0x400, MODEM_SYSCON 0x20109c00/0x34, MODEM_LPCON
0x2010f000/0x5c, via named platform resources and checked exact
range then devm_ioremap_resource. Read HP regmap first. Require
nonzero/non-all-ones PMU main state, HP gate=1, HP conf=0x25,
active PD bits clear and both force controls low six bits=0x1c.
Only then map modem windows. Read date registers, read selected
clock configuration and ICG registers twice, recheck force policy.
No writes or interrupt enables. This is a conservative experimental
gate for this observed boot, not a proof of all power transitions
or protection against arbitrary concurrent firmware actions.
DT remains disabled in normal kernel tree.
Checkpatch 0 errors/warnings, full XIP and DTB build status 0,
no warning/error lines. Reproduced bench overlay
wifi-pmu-snapshot-bench.dtso, preserves prior board MTD rootfs.

## Physical boot capture

Candidate size 4306700, SHA256
4d894dd2094e22ac630d1bc32da0aa49b253c32a6f4f0e5748b7d23eabfa9751.
Bench DTB 11147 bytes SHA256
5cf755dcfb84931dfaf59bfff746e14510e1d4d7afc064168fc0180ee0f966e3.
BSDIFF40 against previous clock snapshot image, 71603 bytes SHA256
e77c98f95960e855d68c241900bd8de6e9edc11281237a1f0cff44690b91c4d2.
Reconstruction verified on Orion.

Original backup enlarged to 4308992 bytes (candidate erase span):
extra sector 0x91b000 read twice identically, 4096 bytes SHA256
f47a8ec3e9aff2318d896942282ad4fe37d6391c82914f54a5da8a37de1300c6.
Extended exact backup SHA256
c90e969674c61327af843562ca37c2c9a81d033dd0a8da1795217e2ed02df970.
Previous DTB erase span 12288 unchanged. Preflight five slots and
both exact spans verified; candidate write and verification passed.

Actual boot logs:

* MAC 120 virq 14 slot 20; PWR 122 virq 15 slot 21, physical masked.
* HP bus=1, MODEM_CONF=0x25; unchanged pre-PLL-source policy.
* PMU active=00000000 pwr=0000001c top=0000001c main=08100800
  state=00802000 clk0=91080002 clk3=ffff0000.
* MODEM_SYSCON DATE=02508080, MODEM_LPCON DATE=02508150, exactly
  the defaults in pinned register headers.
* CLK_CONF=00201002, CLK_CONF1=00000000,
  SYSCON ICG=00000000, LPCON CLK_CONF=00000004, LPCON ICG=00000000.
  Thus analog I2C root gate bit2 already set; no Wi-Fi/FE gates in
  CLK_CONF1; ICG maps not configured. Do not clear the preexisting gate.
* Linux RV32 6.18 CramFS mounted, both harts, IRQ counts 0/0.

Harness expected sysfs wifi-irq, but adding reg resources renamed
platform device to 20704000.wifi-irq. Live test exited 1 before
its idle and rebind tests; do not label full session PASS.
Independent offline verifier verify-pmu-capture.py checked exact
boot messages, date values, source mapping, zero IRQ counts and
runtime profile from recorded UART/probe logs, PASS on Orion and
again on VPS after hash-verified transfer. Marker
S31_MODEM_WINDOW_BOOT_CAPTURE_PASS. Driver logged successful
register reads, no subsequent probe error observed.
This demonstrates actual internal modem read access in this boot.
Post-boot resampling and reassociation were NOT tested.
Corrected private probe-wifi-irq-corrected.py syntax checked;
not executed. Historical U-Boot reserved-memory warning and
rdinit=/init warning also present in previous candidate capture;
not newly introduced here; no broad claim of kernel stability.

Rollback both exact spans and five original slots verified,
explicit reset confirmed Linux, both harts and eth0; screen zero
matched records; UART free. Original live session status remains 1.
No need to reflash solely for stale harness name.

Evidence private Orion s31-wifi-pmu-snapshot-20261128 and
VPS wifi-pmu-snapshot-01; summary archive 24816 bytes SHA256
443ca301935d7b7caf5c78a6e843afdb313e005e2e863d464cf7bb8bab7189ad,
manifest verified after transfer. Candidate UART 15538 bytes
SHA256 23f5b9f141542705fc28dea2ed6df32fdb674af9f5aa06400492b21133f6a710
replicated and independently parsed on VPS. Restored UART 25773
bytes SHA256
923286e5180aa009d4a0a71c872c26122ff4424ccf11ee11586a6940de7875e4
retained on Orion. No raw logs or vendor code published.

## Next increment

Clock lease with explicitly owned fields and preserved baseline
(especially analog-I2C), shared regmap/CCF ownership, qualified ICG
policy and PLL source/lock dependencies. IDF enable path initializes
ICG maps before module gates; do not skip it or blindly copy full
MODEM_CONF writes. Verify mask/restore and shared peripheral
regression before invoking PHY. No PLL write or actual IRQ dispatch
qualified yet. No upstream PR.
