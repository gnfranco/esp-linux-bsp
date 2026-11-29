# S31 native PHY services hardware and ROM access gate (2026-11-29 UTC)

Continuation of NATIVE-WIFI-XTAL-SERVICES-20261129.md.
BSP service prototype e4f1266; original clock kernel 821388b1a34e.
No vendor PHY calibration, MAC start or RF execution.

## Physical RV32 service tests

The pinned standalone service test built by the 14.1.1 toolchain
was stripped (not relinked) to 54508 bytes, ELF32 single-float ABI.
Private phy-services-hardware-01/test-rv32 SHA256
55df9bece695213d1bd29568bfd1fd960468f3e775a376ccb0397699c5a92782;
gzip 36600 bytes SHA256
06b6b180d718ccdae68976b0c139f8e697416e5e66da954d148da073a3529ee7.
Transfer to Orion and decompressed target digest verified.
First physical attempt reused the prior clock-test DTB, which
advertised RV32IMAC despite CONFIG_FPU=y in the candidate kernel.
Harness rejected F absent before execution (status1), exact
original flash restored, original runtime and UART free.
This does not invalidate the earlier clock experiments, which did
not need userspace F. The original lab image also advertises IMAC.

Added separate f-only.dtso for both CPU nodes, setting riscv,isa
and riscv,isa-extensions to include F only (no D); this is the
previously qualified F-only hardware experiment policy. No other
DT properties modified. Applied to earlier XTAL benchmark DTB.
F-only DTB 11599 bytes SHA256
a94c08e4e571f702c955ccb9b6b5f5bfcd76657cf2c364c09180e5251d8be550;
overlay SHA256
2f4f90be8ad142707f90d818df2b6c653f2b372916afca922ad61d57534c6798.
Kernel XIP unchanged 6b752221399babddcc903fe6664e4efc46b5299337413db0ca321dd918859bf2.

Second physical candidate: Linux RV32 6.18 CramFS, both harts
advertise rv32imafc, /dev/full present, eth0 present. Upload to
temporary RAM directory, no USB write. SHA256 matched. Executed
one full standalone test (20,000 protected increments, robust
mutex owner death, wrong owner, reentry, unmatched exit, logging
content/return/error, clock init/rejection). Expected aborts
contained in child processes. S31_PHY_SERVICES_HOST_PASS (test
marker reused on target), TARGET_WORKLOAD_PASS 1,
S31_PHY_SERVICES_HARDWARE_PASS. Same boot ID, both harts/eth0
after test; temporary artifact removed. No screened kernel faults.
The clock argument is synthetic in this service test, not yet
connected to the physical XTAL observation; internal critical
prototype not wired to vendor callbacks. No ISR or vendor code.

Exact two original erase spans and all five original flash slots
restored and verified; explicit reset, original runtime both
harts and eth0, UART free, FINAL_STATUS=0. One successful workload
execution, not a long SMP regression.
Private evidence archive 20658 bytes SHA256
a2d724690c2b0ca4166bea2712df647768eab59250626d21ff2d6b8701545836
replicated and manifest-verified in phy-services-hardware-01;
includes first attempt failure. Raw UART on Orion
s31-phy-services-f-only-20261129: candidate 125172 bytes SHA256
40ce67f7b34494b4b87ec1336319622ae79fd9dec48b2dfddfa257961bd5839f;
restored 25767 bytes SHA256
27cb40dc760d3510b9fcae950f5333fa7d6134806354690140fc67f3a651ac52.

## ROM read-only diagnostic

Three additional official ESP-IDF sources at
fff9895c82d744c7237be8847347bdd1b07c6643 verified against Git
blob and SHA256: soc.h, memory_layout.c, ets_sys.h. Private
phy-rom-sources-12/sources.tsv SHA256
516f53f532daa2c334665817ad32a6b52d3790a2543a65a10c1d15402e46f59e.
Masked ROM range 0x2f800000..0x2f850000; internal SRAM
0x2f000000..0x2f080000. IDF ROM stack top 0x2f07cfb0, size
0x2000, heap reserves upper region; pointers 0x2f07fc3c and
0x2f07fc40 are outside current DMA pool (ends 0x2f070000).
Not proof that Linux owns ROM data. OpenSBI M-mode calls ROM
for reset/cache; broad APM grant alone not proof of S-mode
or U-mode ROM execution. Linux Sv32 ioremap is not identity
mapping; kernel PAGE_KERNEL_READ denies write and execute.
No new broad direct mappings.

Kernel commit 24df98b8959af2b73aae4945d2cbb5e7ead5bacc.
Opt-in esp,modem-rom-snapshot, boot only, requires XTAL snapshot,
prior clock probe successful and physically masked radio IRQs.
After clock lease restored, reserve two exact named ranges:
0x2f800000/0x2000, 0x2f07f000/0x1000. Temporary
ioremap_prot PAGE_KERNEL_READ and copy_from_kernel_nofault.
RISC-V extable handles ordinary load faults; cannot guarantee
recovery from bus hang or machine-level fatal error. Samples
only ROM chip/ECO words at offsets 0x10/0x14, entry words at
0x40 (ets_get_cpu_frequency), 0x584 (abs), 0x11f8
(phy_param_addr), 0x11fc (phy_get_romfuncs); SRAM words
0xc3c (rom_phyFuns), 0xc40 (phy_param_rom). Double reads,
reject unstable or all-zero/all-one entry words. Unmap/release
both ranges, no writes, no ROM execution or userspace mapping.
Identity words not interpreted without supporting source.
No callback table initialization, no privilege escalation.

Full xipImage/dtbs build status0, no warnings/errors,
checkpatch 0/0. Private wifi-rom-snapshot-01:
XIP 4318988 bytes SHA256
72d9172298dd1425ffd5d36166696bcfc6624dde66b7f0498c344a8db0239418;
DTB 11670 bytes SHA256
b34eb44c749c769c80693d300aa54ccc354d1fc6d031df3921061a4a9a8e8972;
delta against XTAL image 75386 bytes SHA256
6acf7e8352153d7b159960f3ad3aa34b41ce51ad1d3fb0c346ca6d63c209bf8b.
DT adds exact two resources and one opt-in to F-only DT.
Extra original sector 0x91e000 read twice identical SHA256
f47a8ec3e9aff2318d896942282ad4fe37d6391c82914f54a5da8a37de1300c6.
Extended XIP erase-span backup 4321280 bytes SHA256
d14134984cee61b48c963c1af945965638a11ab872ea81b8488930bbea135d26.
DTB backup unchanged 12288 bytes. No upstream PR.

## ROM physical result and rollback

Candidate boot and live harness passed (status 0), F-only DT,
ICG/PLL/BB/FE/calibration clocks and both BBPLL reads repeated,
42 SAR checks passed. After release, two read-only samples of
all eight words agreed. ROM identity chip=0x20, eco=0; raw
values, not independent chip/revision qualification. ROM entry
words are JAL x0 (opcode 0x6f, rd 0); decoded destination of
ets_get_cpu_frequency: 0x2f8036de; abs: 0x2f821a8c;
phy_param_addr: 0x2f824a8c; phy_get_romfuncs: 0x2f824a82.
All destinations within pinned masked ROM range. No destination
body inspected or executed. SRAM rom_phyFuns word=0x2f07f944
(in ROM-reserved top SRAM), phy_param_rom word=0. Nonzero pointer
is not proof of initialized table contents or ownership; null
parameter pointer must be handled before PHY invocation.
ROM mappings released without writes. Both Wi-Fi IRQs remained
physically masked, zero delivery before/after idle; RV32 Linux
6.18 CramFS, both harts, eth0 present. No screened kernel faults.
S31_WIFI_ROM_SNAPSHOT_PASS, one candidate boot. No RF execution.
Exact two erase spans and all five original flash slots restored
and verified, explicit reset confirmed original runtime, both
harts and eth0; UART free, FINAL_STATUS=0.
Evidence archive 23990 bytes SHA256
01d4ed40736de8f586d194830a69a7e78bcaf2aa1e0b4c3bbd22bbb9b56cf09b
replicated and manifest-verified in private wifi-rom-snapshot-01.
Raw UART retained on Orion s31-wifi-rom-snapshot-20261129:
candidate 55163 bytes SHA256
dc2abdf4bb589c95e413f479c1bb65f06801e0dc4b184b5a2eb2efd3c9d2dec8;
restored 25760 bytes SHA256
ce4a251ee6b9d6ecefacb9b09557447a23796539a7ec1f923fe8c621025ba241.
No vendor binary or raw UART published; no upstream PR.

## Next increment

Inspect the fixed abs ROM destination instruction sequence and
qualify a narrow executable ROM mapping and safe return/trap
containment for a pure integer function before any PHY call.
Inspect actual table fields at 0x2f07f944 read-only, and qualify
ABI, memory ownership and cleanup before installing parameters or
callbacks. The current kernel only proves S-mode read access;
no U-mode mapping or executable permission has been tested.
Keep the F-only DT overlay in subsequent userspace candidates.
