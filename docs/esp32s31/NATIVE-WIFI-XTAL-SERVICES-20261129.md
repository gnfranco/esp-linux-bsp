# S31 crystal indication and PHY service link proof (2026-11-29 UTC)

Continuation of NATIVE-WIFI-PHY-ENTRY-20261128.md and
NATIVE-WIFI-ANA-I2C-20261128.md.

## Codex execution and reproducibility

Codex CLI 0.172.0, gpt-6.2-astra medium, timeout increased from
160 to 300 seconds, exit 0. Container cpu.max 100000/100000
(1 CPU), memory.max 1073741824 bytes; no OOM or OOM kill
reported. No evidence that previous exit 124 was a quota
or provider timeout. Local partial clone attempted a fetch
during source discovery but DNS failed; verification used
cached sources. New service code published in BSP e4f1266.
Supervisor independently reran the published build script:
normal host, ASan/UBSan (leak detection disabled), RV32
static link, enum compatibility checks PASS. Tests include
20,000 protected increments, incorrect clock init/read,
recursive/unmatched/foreign unlock and abandoned owner,
logging length/content and ENOSPC. RV32 binary not executed.
Private codex-phy-services-01/supervisor-final.log.

The 15.2.0 RV32 toolchain has soft-float startup/libc only;
attempted ilp32f executable link rejected. The existing
14.1.1 toolchain provides RV32 ilp32f multilib, verified
ELF32 RISC-V single-float static binary; no ABI override.
Private independent/test-rv32-alt SHA256
1896a8291d0d0afc302baac2a563fa19c421f8e968109c1b0f7434ea20d714b7.
No synthetic clock observation treated as silicon evidence.

## Offline link proof

Private codex-phy-services-01/link-proof. Pinned libphy.a SHA256
116c7c3a55e2ddfd7937edad2667b5d64717f1967519a0201ca6354246f0b1a2.
With 14.1.1 toolchain compile service.c using -march=rv32imafc
-mabi=ilp32f -std=c11 -O2 -Wall -Wextra -Werror -Wformat=2
-pthread -ffunction-sections -fdata-sections -c. Link using
ld -m elf32lriscv -r --gc-sections --no-relax with roots
register_chipv7_phy, phy_close_rf, phy_xpd_tsens,
phy_wait_freq_hw_hop_done, radio_phy_clock_init, service.o
and pinned archive. Strong definitions for phy_printf,
rtc_clk_xtal_freq_get and radio_phy_clock_init; the two
previous unmapped vendor symbols no longer undefined.
144 prior external names minus two resolved, plus 15 new
ordinary libc/pthread runtime names = 157 total; ROM mapping
and runtime linking not yet proven. No executable vendor
call, no use of weak I2C critical callbacks, no arbitrary
MMIO or firmware exclusion claim. The older Wi-Fi logging
link proof also defines phy_printf; choose one implementation
on eventual combined link, do not link both.

Private service.o SHA256
ec5ad4cb0183e1589682169703a6da70858b2ff6e3c550d1166d5bfacfb5fcea;
closure.o SHA256
b41830bd637ddb31e5433059e07c33361fd938200cb4839ec8b0fe2ec32c2c35;
undefined.txt SHA256
16efcfdd6a80ed39d73c1890609c50096b647ed3627c7f58b3d80ea8a9fd03cc.
No vendor object or source published.

## Silicon clock indication diagnostic

Official IDF fff9895c82d744c7237be8847347bdd1b07c6643:
clk_ll_xtal_get_freq_mhz reads LP_CLKRST.hp_clk_ctrl.clk_xtal_freq;
rtc_clk_xtal_freq_get asserts 40 MHz and returns soc_xtal_freq_t.
Three pinned source files in private
codex-phy-services-01/clock-evidence/sources.tsv SHA256
b1ae9c75411beb05209ee6f1874eb6745dbce7454500d707467f54655a7f9c81.
Earlier pinned lp_clkrst_reg.h defines LP AON HP_CLK_CTRL
offset 0x48, bits6:0 RO frequency indication. 40 and 48 are
documented indications; S31 SDK enum supports 40.
Kernel 821388b1a34ebd50d400342a711f9b8ea7a7f896,
opt-in esp,modem-xtal-snapshot requires SAR snapshot.
Uses previously qualified LP AON syscon, two reads per SAR
observation, rejects unstable word or value other than 40,
logs baseline/restored. No XTAL, PLL, clock divider or reset
writes added. This is hardware-reported frequency indication,
not an oscilloscope measurement. A future Linux service must
receive a qualified observation, not an arbitrary constant.

Full build status 0, no warning/error lines, checkpatch 0/0.
Private wifi-xtal-bench-01 XIP 4314892 bytes SHA256
6b752221399babddcc903fe6664e4efc46b5299337413db0ca321dd918859bf2;
DTB 11583 bytes SHA256
b7a82b2844ce9375f403b261753ab7a0fb34326055c5e0964b652000f1b396de;
delta against previous analog-read image 116391 bytes SHA256
7616090c8a230fe89d472b6c2ccf7fd57b8b2be9b792ed812ca2a383fbe8e194.
One extra opt-in property; known board DTB reconstruction and
exact erase-span backup verified on Orion. Original XIP span
4317184 bytes, DTB span 12288 bytes. No upstream PR.

## Physical result and rollback

Original five flash components and exact erase spans verified,
candidate programmed and independently verified. One boot:
LP HP_CLK_CTRL=0x00000028, MHz=40 at baseline and restored;
all 42 SAR observations also passed paired XTAL checks. Previous
ICG/PLL/BB/FE/calibration-clock transaction and analog reads
regressed successfully (two master1 BBPLL reads returned 0xc1).
Both physical IRQs masked, counts zero before/after idle, both
harts and eth0 present, USB devices enumerated. No screened
kernel faults, no traffic/USB data-transfer test, no RF/PHY call.
S31_WIFI_XTAL_BENCH_PASS, candidate status 0. Exact two erase
spans and all five original flash slots restored and verified.
Explicit reset confirmed original runtime, both harts and eth0;
UART free, FINAL_STATUS=0. Hardware indication is not independent
frequency measurement; service still requires a qualified provider
and has not been executed on the target.
Evidence archive 22824 bytes SHA256
fdcfa271ec3cb6e0aaa30316ef176581660430e661712a288b4324705582a0eb
replicated and manifest-verified in private wifi-xtal-bench-01.
Raw UART retained on Orion s31-wifi-xtal-bench-20261129:
candidate 54790 bytes SHA256
e00880944f1015e4dbad464dc6e18ed9f03af3284a3051dd1b85dc24dfa5877d;
restored 25773 bytes SHA256
33c5179266c09d2c455491e37462a88639e4cbe397e495afac89ae6e47455bba.
No raw logs or vendor code published. No upstream PR.

## Next increment

Qualify ROM entry privilege and data lifetime: map shows rom_phyFuns
0x2f07fc3c, phy_param_rom 0x2f07fc40, _rom_eco_version 0x2f800014.
Disassembly of phy_get_romfunc_addr calls phy_param_addr and
phy_get_romfuncs, stores the returned pointer and installs callback
addresses at offsets including 0/4 (weak I2C critical callbacks).
Do not call this initializer before verifying actual ROM/table
memory ownership and callback ABI, mapping/execution privilege,
ECO and proper shutdown. Current services do not implement these
weak callbacks; their internal mutex is process-local only. First
physical RV32 service tests and a minimal safe ROM-call experiment
are appropriate before full calibration; no vendor execution yet.
