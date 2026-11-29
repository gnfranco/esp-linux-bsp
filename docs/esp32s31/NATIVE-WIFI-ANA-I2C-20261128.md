# S31 modem analog I2C fixed BBPLL status read (2026-11-28)

Continuation of NATIVE-WIFI-CAL-CLOCKS-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
803a423770da9b5ad34ce91cb15e10d126e85b55.

## Pinned contract

Five additional files from ESP-IDF fff9895c82d744c7237be8847347bdd1b07c6643
verified against Git blob and SHA256: regi2c_impl.c, modem/i2c_ana_mst_reg.h,
esp32s31.rom.phy.ld, regi2c_bbpll.h, rtc_clk.c. Private manifest
phy-regi2c-sources-11/sources.tsv SHA256
72877442e88e960e6c5918a0b1e09fa1c00e6428320bbf120ea4dafb838a6771.
Modem analog master 0x2010f800, span 0x40, distinct from LP
analog master 0x20813000. DATE at 0x3c bits27:0 default 0x2411290.
CTRL0/1 at 0/4, BUSY bit25 RO, WR bit24, data bits23:16,
address bits15:8, slave bits7:0. ANA_CONF1 0x1c active-low block
select bits15:2 (14 slaves), ANA_CONF2 0x20 route bits17:4.
BBPLL slave 0x66 uses select bit7 and route bit9. If route bit
set use master0, otherwise master1, as in regi2c_enable_block.
BBPLL register 8 includes OR_CAL_UDF/OVF/END and OR_LOCK bits4:7.
The SDK low-level code waits for BUSY before/after command, has
no bounded timeout; its wrapper serializes access and reference
counts root gate across PHY/PLL/ADC/RNG users. The ROM PHY linker
map also declares parallel and burst operations, not covered here.

## Implementation and scope

Opt-in esp,modem-ana-read-bench requires previous calibration
clock bench and inherits boot-only execution, mutex, named MMIO
resource claims, masked radio IRQs, complete BB/FE/shared
clock policy and exact SAR reference. Does not prove exclusion
of firmware or other hardware agents. Root I2C clock already
enabled in LPCON (bit2), preserve it. No LP I2C access, no
master reset or clock/divider/power change. Snapshot identity,
both CTRL words, selection, routing, timing, PMU analog policy,
arbiter and burst error bits. Require both masters idle,
arbiter enabled, no burst error and stable selection/route.
Select only BBPLL using known active-low slave bits; preserve
other writable fields and check full readback. Two fixed read
commands 0x0866, WR clear, bounded polling (10 ms). Verify
BUSY clear, command echo and data, require nonzero matching
response for a successful experiment. Does not independently
prove a BUSY edge or physical frequency, no ACK signal claimed.
Restore selector before releasing calibration clocks; verify
route/timing/date/PMU/SAR and IRQ/clock policy. Do not replay
CTRL baseline because writing CTRL initiates another transaction.
On uncertain completion/restore retain prerequisites and latch
fault until reboot. No write command to analog slave, no
vendor PHY execution or RF operation.

## Artifacts

Full xipImage/dtbs build status 0, no warning/error lines,
checkpatch 0/0. Common DT disabled. Private wifi-ana-read-01:
XIP 4314892 bytes SHA256
0132dcb68f52ddd1fa87dd83a6097371bbc7cd95398076d6c09f7ecdcf0acbd0.
DTB 11547 bytes SHA256
d1dfef9d529a06bc1c77fd135d808fcfdefcad2518ee72969bf6ef88fbab6496.
BSDIFF40 against previous calibration image 72263 bytes SHA256
5d59d0bd84ea5da2c47101b808f9593ad3904903fd7515df9d784137f1855b7b.
Verified reconstruction on Orion. DT adds opt-in and one
exact named MMIO aperture. Original erase-span backups
DTB 12288/XIP 4317184 cover candidate.

## Physical result and rollback

Original five flash components and exact erase spans verified,
candidate programmed and independently verified. One boot:
ICG ACTIVE, PLL source selected, BB/FE/shared calibration gates
held. Analog master DATE 0x02411290, both CTRL=0, CONF1=0x2d,
CONF2=0x4, PMU analog peri 0x40000000, timing words
0x07000000/0x06000000, arbiter 0x42, burst status 0x40000001.
Master1 selected. Two read commands returned CTRL=0x00c10866,
data=0xc1 both times, no BUSY or WR bit on completion. BBPLL
status bits7/6=1 (reported lock and calibration end), bits5/4=0
(no overflow/underflow reported); not a frequency measurement,
not proof of lock of all PLLs and not RF PHY calibration. CONF1
restored exactly 0x2d, other observed config unchanged; CTRL
contains completed read result intentionally, not replayed.
42 SAR double-sampled comparisons succeeded. All calibration,
FE, BB, PLL-source and ICG leases restored. Both physical IRQs
masked, counts zero initially and after idle; driver bound,
RV32 Linux 6.18 CramFS, both harts, eth0 present, USB devices
listed (no traffic or transfer regression). No screened kernel
faults. S31_WIFI_ANA_READ_BENCH_PASS, candidate status 0.
Exact two erase spans and all five original slots verified after
rollback. Original runtime confirmed by explicit reset, both
harts and eth0; UART free, FINAL_STATUS=0.
Evidence archive 23167 bytes SHA256
6a01cf3e9a12f6fada022bc324875aeee4b62354db48a0f2bf4718d154d1785d
replicated and manifest-verified in private wifi-ana-read-01.
Raw UART retained on Orion s31-wifi-ana-read-20261128:
candidate 54671 bytes SHA256
bea93a6d8a8450bac6f3a8270c719018d939f4aab95f76abb95612329cb0273a;
restored 25775 bytes SHA256
1e8bf8ab4fc10170b95189a222d5e19c1dea4dadf3d27d98d8cd3213fc1ffc7b.
No vendor code or raw logs published; no upstream PR.

## Next step

Prepare register_chipv7_phy(init_data, cal_data, mode) invocation
contract. Verify pinned ABI, library dependencies, ROM entry
privilege, actual calibration storage size/alignment and factory
MAC policy. IDF phy_enter_critical/exit implement ISR/task
critical sections; vendor ROM parallel/burst and raw analog I2C
operations still need serialization and timeout/lifetime analysis.
Establish phy_close_rf and wait-for-frequency-hop completion,
calibration mode/regulatory parameters, and preservation of USB
and shared SAR/PLL resources before vendor execution. Fixed read
success is not general-purpose analog I2C ownership or write support.
