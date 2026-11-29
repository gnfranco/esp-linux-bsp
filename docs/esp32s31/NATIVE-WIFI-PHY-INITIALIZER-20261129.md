# S31 vendor PHY initializer in private Linux state (2026-11-29 UTC)

Continuation of NATIVE-WIFI-PHY-ROM-POINTERS-20261129.md.
Kernel experiment/s31-native-wifi-irq-broker remains 24df98b8959a.
No new kernel or OpenSBI change. This is the actual vendor
phy_get_romfunc_addr() routine, not register_chipv7_phy().

## Build and isolation

Pinned libphy.a SHA256
116c7c3a55e2ddfd7937edad2667b5d64717f1967519a0201ca6354246f0b1a2.
GNU ld -r --gc-sections --no-relax root phy_get_romfunc_addr.
144 undefined symbol names; 139 direct, unique verified ROM/SRAM
assignments and five provided by Linux toolchain/services:
__divdi3, memcpy, memset, phy_printf, rtc_clk_xtal_freq_get.
The absolute symbol assignments are a link proof, not a proof of
executable/data mappings for all 139 symbols. Only two audited
ROM pages are mapped at runtime. Pinned manifest and every listed
Git blob verified. ELF32 single-float static link via toolchain
14.1.1; no ABI override or unresolved symbols.
The first link reported a malformed EH frame header diagnostic
from the relocatable archive. Removed only .eh_frame and its
relocations from a private copy for this bounded C test (no
unwinding through vendor code); retained unmodified closure.o.
Final link has no warning/error output. Do not extrapolate this
workaround to production exception/unwind support.

Reproducible script experiments/s31-native-radio/
build-phy-initializer-shadow.py builds in a fresh private directory
with pinned archive/ROM hashes, strict warnings, checks on the
two initializer call targets, parameter size and strong guards.
Reproduced exact executable and gzip SHA256 independently.
Private phy-initializer-01:
closure.o SHA256 5678a0e19fc674236cd11757e2dd7b4fd991e0865735134d36dd79819a70a8f3;
closure-test.o SHA256 d9a227df0b2b94215ab5b09fb9d9f1a61c9c4022390f3b396896e966b9d68d71;
rom.ld SHA256 46b2f6c78a5399aa15f62af793843cec51da3852b3bf3be2375dd3218c504125;
final disassembly SHA256 b9317ef64503fda17dcbcf0c9f31665c57b5ef30c671108a888406a1f95ebc04;
initializer-final-rv32 55084 bytes SHA256
484b8a2127fe566405ae3a7f62953c3b5500709ed5e2337b8d54ba3dd0067909;
gzip 32909 bytes SHA256
232580b332c1a647e6e64faa5a14b95b2e0d8e6b324167484e22fdb0b2f3798a.
Repro log SHA256 5f7a785c93c1327a6534237db19f3422855073c09ce79cbf50e55779ed298cf5.
No proprietary archive, relocatable object or executable published.

Trusted root laboratory only: /dev/mem O_RDONLY, exact two
ROM pages 0x2f801000 and 0x2f824000 mapped RX at identical
virtual addresses using MAP_FIXED_NOREPLACE; instruction
fingerprints checked. Physical top SRAM state page 0x2f07f000
read-only, original 13 callback words and both pointer slots
must match known state. Copy 32 observed words and two slots
to a private anonymous RW page at same virtual address, with
canary bytes for rest. No physical peripheral mapped.
Actual initializer calls only the two previously audited ROM
leaves, stores private parameter pointer (492-byte initialized
vendor object, not RF calibration data), and replaces 11 table
entries. Two critical callbacks are deliberately strong abort
guards, NOT functioning PHY critical sections. Other nine
patched callbacks are vendor functions; none called. Entire
private page checked against expected 12 word changes (11
callback addresses + parameter pointer); parameter contents
unchanged. Repeat call must leave exact same state. Unmap
shadow, remap physical read-only and compare original 32
words and two pointer slots. Separate child per hart, alarm
5 seconds, verify affinity and returned CPU. No RF, calibration,
callback invocation, hardware MMIO, clock change or DMA.

## Physical evidence

Reused previously qualified XTAL/F-only candidate:
kernel 821388b1a34e XIP SHA256
6b752221399babddcc903fe6664e4efc46b5299337413db0ca321dd918859bf2;
F-only DTB SHA256
a94c08e4e571f702c955ccb9b6b5f5bfcd76657cf2c364c09180e5251d8be550.
No new kernel build needed. Before write verified original five
flash slots and exact erase spans. Uploaded verified test
binary to tmpfs, no USB write. Both harts RV32IMAFC, no D.
PHY_INIT_VENDOR_PASS cpu=0/1 param_bytes=492 callbacks=11,
PHY_INIT_PHYSICAL_UNCHANGED cpu=0/1, S31_PHY_VENDOR_INITIALIZER_SHADOW_PASS.
Four actual initializer calls (two each hart); first complete
per-hart patch and repeat state unchanged. Candidate same boot
ID before/after, both harts, eth0 present, no screened faults.
Temporary app removed. S31_PHY_INITIALIZER_HARDWARE_PASS, rc0.
Original two erase spans and all five flash slots restored and
verified, explicit reset original runtime, both harts/eth0,
no screened faults, UART_FREE, FINAL_STATUS=0.
One candidate boot; no full peripheral/traffic regression.
Private evidence archive 20948 bytes SHA256
50ca1f0fef1e474eb12f0c5489e74b495ec75e54418bd9301abb5f51cd0b5f9d,
replicated and manifest-verified in phy-initializer-01.
Raw UART on Orion s31-phy-initializer-20261129:
candidate 117716 bytes SHA256
df774061d758c1da189a79e059139bbd5e7dd5fe7731c4e66fd3f7030c3dfa2b;
restored 25761 bytes SHA256
1e3e87328edb51435e3d0e2f8d9ba2bd163d513d951a0fcfb657db7573a1617f.

## Critical path to RF calibration

Audit actual register_chipv7_phy (private register-chipv7.dis
SHA256 04a0534e31d2b2387c9085373dd11abfb723dd39aa52eaef8e7d86fdd2e75bfa).
At +0x60 calls qualified initializer; then +0x6c/+0x78 RMW
0x20109c18 clearing bit1. Pinned modem_syscon_reg.h identifies
WIFI_BB_CFG at that address but documents whole word R/W
without bit semantics. Then force TX/RX off, freq module reset,
disable hardware frequency setting, analog I2C master reset.
These are real hardware effects even before RF calibration;
previous read-only BBPLL proof and temporary clock leases do
not authorize them. Later +0xf6/+0x102 sets bit2 at 0x20100800
in FE aperture, calls phy_rf_init/phy_bb_init, clears bit2,
then temp init and calibration backup/recovery. Must qualify
ownership and shutdown rather than broad raw MMIO grant.

register_chipv7_phy_init_param separately inspected (private
register-init-param.dis SHA256
4b891594d34a5a34efa7048d78dc9ea53ed79bf781d94616b5de3230354cab01).
Leaf, byte loads/stores only, no calls or hardware access.
Copies 71 bytes from selected offsets of 128-byte init data
to the local parameter object; next include in isolated
preflight with real pinned init data and exact expected diff.
Do not invent RF parameter values or publish vendor data.

Prioritize a persistent, exclusive kernel-managed radio resource
lease spanning real calibration + teardown; the current boot-only
bench restores all clocks before the user process starts.
Keep MMIO policy scoped and fail closed, establish analog I2C
reset ownership, callback ABI/real synchronization and ROM
absolute references. Validate factory MAC and 1904-byte RF
calibration buffer with correct lifetime/alignment. Shadow page
is useful for CPU-visible state but not yet proven appropriate for
DMA or cross-context hardware. No production /dev/mem solution.
No full calibration, RF transmit or upstream PR authorized by
this test.
