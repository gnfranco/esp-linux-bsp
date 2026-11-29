# Factory MAC and ECO0 ROM shutdown/FE observation

Continuation of NATIVE-WIFI-PHY-CRITICAL-PHYSICAL-20261129.md.
Previous commit 1f6d166, corrected non-radio recovery 047a032d.
This round has no real RF entry, no PHY shutdown invocation, no
eFuse programming and no direct writes to the new FE aperture.

## Factory MAC provenance

Orion s31-factory-mac-20261129. ESP32-S31 ECO0 ROM read-mac with
esptool --no-stub; no flash write. ROM output contains the same
MAC twice (connect banner and command result). Compare the unique
address privately with the existing Linux dwmac-esp32s31 eFuse
factory log and live Ethernet address. Six-byte globally
administered unicast factory address, byte-for-byte match;
Ethernet local address derived from factory+1 per driver.
Both harts, CramFS, eth0, USB and retained 64-byte DMA alignment
confirmed after reset. Status0, UART free. Private files mode 0600,
actual board address not copied to git or other machine.

wifi-factory-mac-audit.py pins four SDK files at
08e0d30a74ad0bfd5a34933142b80f45619ee410 and checks block1
descriptors 40,32,24,16,8,0; RO low32/high16 registers +0x50/+0x54.
SDK 08e0d30 includes SOC_IEEE802154_SUPPORTED=1 and a generic
factory MAC helper that inserts EUI-64 extension bytes. Use
explicit six-byte factory fields for the PHY MAC buffer instead
of assuming generic helper output is six bytes. The older SDK
source used in prior ABI analysis is a different revision; do
not infer a same-revision SDK buffer defect from this comparison.
Parser handles two identical ROM lines and shell RC suffix.
4/4 source pins, two sources and five synthetic negatives PASS.
Actual MAC remains only in the private Orion evidence.

## Read-only ROM snapshot

rom-phy-shutdown-read.c (RV32IMAC ilp32), exact chip word 0x20,
ECO0. Restricted fixed ROM entry list; open /dev/mem O_RDONLY on
existing non-radio recovery image, map only ROM RO, no execution.
Decode JAL x0, reject out-of-aperture targets; 64 double-read
words per entry, 256 total; target binary digest checked, bounded
child alarm, temporary tmpfs removed. Same boot ID, both harts
and retained DMA marker before/after, no screened faults.
Orion s31-rom-shutdown-read-20261129, status0, UART free.

Binary SHA256 b32000daf432b90edb690f3c5edcd8bbd4d2866d58e74699b8c7845f195be32f
gzip SHA256 44ba4c2b5d0c99f916441ac23940f11bb45ca49d8d29a704baa3cb14ef2533fe.
Private ROM snapshot SHA256
3ba413b2f5a06790bc70dd5d14f9594ff27c57e6f6db1edae13d20e20558e4b1,
gzip SHA256 385bb4ceab6c4e6ca429da1729ec8b1f7b5a48804c19c64bd5bc34884d607964.
Replicated to linvora-dev phy-critical-hooks-01/shutdown-rom-01,
verified and independently disassembled with GNU RV32 objdump.
wifi-rom-shutdown-audit.py pins four body fingerprints, JAL
targets, official map symbol names, word order; 3/3 mutation refusals.

ROM phy_dis_hw_set_freq at 2f824fb2 sets bit31 of 0x2010001c
then tail-calls a common helper with a0=2.
ROM phy_wait_freq_set_busy at 2f824fc6 polls 0x20100028 bit8
until set, without software timeout. This is different from the
archive's phy_wait_freq_set_busy_new (two other reads and zero return).
ROM phy_force_txrx_off at 2f827bb0 RMWs bits11:8 of 0x20100890
with sequences conditional on the argument; no general RF quiet
acknowledgment is established by this control register alone.
ROM phy_i2c_master_reset at 2f8260d0 calls indirect hooks through
SRAM table 0/4, tests BUSY bit25 of each analog master CTRL and
writes bit26 to reset if busy, loops on bit25. No execution.
These ROM paths can have unbounded waits and must not be blindly
called from an ordinary kernel or userspace context.

## FE runtime observation

Default-off esp,modem-runtime-fe-observe depends on BBPLL read and
all prior restricted profile gates. Root owner maps and reserves
0x20100000..0x20100893, a new exact aperture of 0x894 bytes.
Three fixed read-only words (0x1c,0x28,0x890), never IDLE or boot
access, no access to vendor helper's 0x2010d800/0x20100030.
Bracket double-sample with full runtime grant/journal verification,
reject all-ones or drift, compare held and expiry observations.
Any uncertainty follows existing quarantine. No new RF permission.
Strict checkpatch 0/0/0, incremental XIP/dtbs build PASS.
test-wifi-runtime-fe.py extracts exact driver function, normal
and ASan/UBSan PASS: 12 negative cases incl. loss of grant,
all ones and drift; wait bit0 intentionally accepted as observation.
Four previous lease selftests sanitized PASS.
XIP 4249292 bytes SHA256
fd899f9d52a26453aa03290a5803e1c18b5dad0d51e2e83fbb181746c98bd86e
DTB 12056 bytes SHA256
9f6cd461360fa760ba8258e0b4fe81ce8fbd5a1858aff2e92c770d6db25e9955
delta e95802127d1ac5a840c129655284f5127232aecf9e3afd8c9fdff5e7a3c649ed.
Before bench: corrected five slots and two exact spans verified;
candidate flash verified. Two physical PREPARED sessions yielded
freq_ctrl=00000000 freq_state=00000000 txrx_ctrl=00800050
rom_wait_bit=0, identical held and expiry for both generations.
Both returned IDLE, prior BBPLL and owner policy intact.
No claim of frequency-busy semantics when the engine is not
initialized. A direct unbounded ROM wait in this state could hang.
Need a scoped initiation/ack contract and bounded wait, independent
TX/RX/analog quiet proof, actual vendor callback/grant integration.
No calibration RF or scan.

Direct implementation; Codex was exhausted in preceding round.

Linux 3539ac3aa85507ca06c678b56c4bcfb1ddb7a7af published.
Full physical regression passed: 10 MMIO reservations, two
masked IRQs, 18/18 clock steps in each generation, 1021/1022ms
expiry service, 406/751 cumulative SAR checks. Four BBPLL reads,
calibration ABI and CPU-only critical hooks on both harts, PM veto,
clean unbind and LP/PAU restore all PASS. Candidate rc0.
Corrected recovery restored exact two spans and all five slots,
original corrected runtime boot PASS, no screened faults,
UART free, FINAL_STATUS=0, elapsed202.17s.
Orion s31-runtime-fe-observe-20261129; replicated summary and
verified manifest at linvora-dev runtime-fe-observe-01/evidence-summary.
Archive SHA256:
35d65c4ef0b2717fca8cb15e8f7eb94acc5eef51f52702506a6c10a3ca66fc70.
No new RF grant or vendor execution.
