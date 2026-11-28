# S31 IRQ-chip allocation regression on hardware (2026-11-28)

Continuation of NATIVE-WIFI-IRQ-GROUP-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker commit
51a40d8e8bdbcccd8298def886be994cd6d53c51.
Added sticky CLIC bad-slot bitmap; ordinary mask readback failures
reject allocation, and future per-CPU allocation also rejects
known bad slots. INTMTX retains the slot on parent -EIO.
Ordinary free clears and reads both route windows; a failed
disconnect retains source and slot reservations. CLIC free
mask failure marks the slot bad, rejected by subsequent parent
allocation. This does not guarantee safe recovery from physical
MMIO failures. No fault injection performed. Per-CPU normal paths
unchanged. Checkpatch zero errors/warnings.

## Full incremental Kbuild

Copied prior prepared native-wifi-f-only-build (140 MiB) into
irq-mask-kbuild-02; baseline kernel and config hashes verified
unchanged. Fresh build had failed due to missing flex; copied
build ran olddefconfig but initially failed on missing bc.
Obtained signed-index Debian bookworm packages bc 1.07.1,
flex 2.6.4 and bison 3.8.2, extracted under private
kbuild-tools-01/root without root or system installation.
Set PATH to its usr/bin and BISON_PKGDATADIR to usr/share/bison.
Kbuild xipImage dtbs completed status 0 before and after the
quarantine patch, with -j1 and pinned GCC 14.1.1 toolchain.
No config delta except new default-off Wi-Fi IRQ option.
Private irq-mask-kbuild-04-build.log and irq-mask-build-SHA256SUMS.
Candidate xipImage 4302604 bytes, SHA256
f9bb589ad1ae7e0ca18e7e369b13a67942a4230d645dcb634ff3e7f6892e88ad.
Config SHA256 551a1671f1297fd48168f544131ad0340f1233ccb6067ff474395a5fc8c0c2c3.
BSDIFF40 delta 70031 bytes against pinned previous F-only image,
SHA256 0b9e4e0a4664603c29205ced64b433d4272bff3335e27625bde42f119d8209cf.
Reconstructed and SHA256-verified on Orion. No artifact published.

## Bench results

Verified original five flash components and exact rollback spans
before programming. Candidate kernel used previously qualified
board-can-selftest.dtb (SHA256
87c8fe870ac985f707aed9974f649d3486ceae12ae987bc597d84a8ce0126106),
not the newly built DTB. That DTB enables internal CAN loopback
test pins and does not advertise experimental F support. Wi-Fi
broker config disabled; no radio IRQ registration or RF activity.
Candidate DTB and kernel verified by esptool.

- Linux 6.18 RV32 CramFS, both harts online.
- Systimer counter increments CPU0=922, CPU1=923; IPI0 and IPI1
  activity on both CPUs. Markers SMP_TIMER_BOTH_HARTS_PASS,
  SMP_IPI_ACTIVITY_PASS.
- CAN0 and CAN1, six cases each, nominal 250 kbit/s,
  data 250/500/1000/2000 kbit/s BRS plus no-BRS and mixed classic/FD.
  1536 FD and 256 classic frames in controller loopback,
  1792 total; no errors or drops in counters.
- ES8311 I2C 384 transactions.
- USB high-speed storage, eight read-only 128 KiB reference
  samples (1 MiB) matching SHA256; no writes/mounts.
- Ethernet carrier, IPv4 gateway ping 10/10 at 1000 bytes.
- All three test commands status 0. Kernel log screen zero matches.
  CANDIDATE_REGRESSION_PASS.
- Restored original full erase spans (12288 and 4304896 bytes),
  verified both and all five original components. Restored runtime
  both harts, eth0; zero screened errors; UART free; FINAL_STATUS=0.

Private evidence on both Orion and Linvora-dev, archive
~/deps/s31-research/wifi-first-20261127/irq-mask-bench-01/bench-evidence.tar.gz
SHA256 8b220d174a220286fdf2b113e36423bf6ca3f0e56e944dd38536e53281998333.
All files verified against archive manifest after transfer.
Orion original directory ~/source/build/s31-irq-mask-20261128.
Do not publish raw logs or identifiers.

## Gate status and next step

Shared IRQ-chip regression passed for tested peripherals in this
session. Not a qualification of actual Wi-Fi sources, physical
IE readback across fault injection, route release/slot reuse,
affinity migration under load, repeated independent boots or FPU
on this kernel revision. No dedicated GPIO/RMT workload was run.
USB/CAN/I2C/eth tests do not establish radio ISR timing/ACK
semantics. No external CAN bus test. Group protocol remains
unwired. Next increment: build the broker enabled but retain a
disabled radio DT; introduce narrowly controlled masked-only
reservation of sources 120/122, validate IRQ domain identities and
physical readback/mapping lifetime before actual event delivery.
Keep radio off until ACK, quiescence, resource and ISR contracts
are implemented and tested. No upstream PR yet.
