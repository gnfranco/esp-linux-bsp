# Fixed BBPLL read inside a physical Linux runtime session

Continuation of NATIVE-WIFI-RUNTIME-HOLD-20261129.md and
NATIVE-WIFI-ANA-I2C-20261128.md. Default-off
esp,modem-runtime-bbpll-read requires the restricted runtime
PREPARED control, LP/PAU inhibit and all inherited dependencies.
Only the pinned slave 0x66 register 8 read is allowed; no
generic command interface or RF entry. Hardware arbiter stays
enabled. No reset of the analog master, no writes to analog slave,
no change of route/timing. Bracket every command with full
runtime verification including clock reservation, LP/PAU,
IRQ and SAR/XTAL checks. Compare exact known stable analog
reference, select slave with active-low selection, master1 route,
two bounded (10ms) WR=0 commands, restore CONF1 to 0x2d.
A completed read result in CTRL1 is not a restorable configuration
word: replay would trigger another command. Verify all other
observed words and stable held sample at expiry. On uncertainty,
quarantine and pin claims; external rollback restores flash.
This is not arbitrary analog ownership or RF authorization.

Offline exact extracted C functions (test-wifi-runtime-bbpll.py),
mock MMIO, 2 cycles, 6 grant-loss boundaries, 16 negative
conditions, normal and ASan/UBSan PASS. All four prior lease
selftests with sanitizers PASS. Checkpatch strict 0/0/0.
Incremental XIP/dtbs build PASS. Direct implementation without Codex.

First candidate XIP 4245196 bytes SHA256
c9bcfeef6cb1b85ee273aef2a312ced26bdc1015f99ef72a8b26cfb052b6a158
DTB 11991 bytes SHA256
54d929a548f3b34f62f13f0b173ad0b04cc1edaded24a066a55e010cdc6f71d0
delta de6a231cd0cd602068cf53aab4185f69d2c3cf16113f9694a142c88fd3b48de8.
Physical first attempt: full 18/18 clock journal acquired,
then BBPLL helper returned EIO and quarantined phase=3
generation=1, attempted=verified=18. No completed read log.
Cause not discernible with initial logging. Candidate rc1,
no screened kernel faults. Exact two spans and five slots
restored/verified, original runtime reset PASS, UART free,
FINAL_STATUS=1 (candidate failure), elapsed151.38s.

Second candidate adds stage and raw-word diagnostics without
relaxing predicates. XIP SHA256
83ed8e6471a1fe2ffe424dea2df76cb3f8a256c8358bcafa4a78d0054a82397e
delta 62266199ea3c07d63db1f98d9abbf613d2eefed2f275a9f156fb2be09ba02510.
DTB unchanged. Normal/sanitized extraction tests PASS.

## Parallel critical-hook ABI inspection

Exact pinned supervisor closure.o SHA256
e62a60970c29473554ea709030bdf8d88e954f50b270d16fc5876b48d812c7a1.
Both phy_i2c_enter_critical and phy_i2c_exit_critical are weak
2-byte functions containing only ret. Four direct pairs of
CALL relocations in closure: phy_close_rf, phy_i2c_init2,
phy_chip_set_chan and phy_chip_set_chan_offset. Three exit calls
are tail calls, one ordinary call. No returned token consumed at
the four observed entries. This supports a provisional no-token
hook shape, not a fully verified C prototype, nesting contract or
complete ROM call graph. Existing radio_phy_critical_enter/exit
model remains Linux-thread-only. Do not execute real vendor RF
closure with empty hooks. Private disassembly in runtime-analog-02.

## Diagnostic result and corrected predicate

Second candidate: baseline matches all nine reference words.
After CONF1 select 0x0000ff7d, both CTRL=0, route=4,
arb=0x42, burst=0x40000001, but CONF1 timing/status
register at +0x0c changes 0x06000000 -> 0x07000000.
No analog slave command issued. Quarantine works as designed.
Pinned I2C_ANA_MST_I2C1_STATUS is RO bits31:24, while
I2C_ANA_MST_I2C1_CONF is RW bits23:0. Only RO bit24 changed.
Its specific meaning is not documented. Accept either observed
RO status ONLY while BBPLL selected, preserve exact RW bits,
require original 0x06000000 again after restoring selection.
No broader masking of drift or arbiter state. Updated extraction
mock models this read-only transition; 2 cycles, 6 grant-loss
boundaries and 17 negative conditions, normal and ASan/UBSan PASS.

Second cycle flash restored and all five slots verified but
first explicit reset boot encountered an original-kernel Oops
(esp-example-tar, CPU1, EPC c00af0e0, badaddr 0000011e,
load page fault). Runtime confirmation failed, FINAL_STATUS=97,
elapsed209.43s. Preserved raw log. Separate reset, without
reflashing, passed original RV32 SMP, eth0, CramFS and screened
dmesg; restore-retry/status=0. Root cause not established; no
attribution to radio code or to USB solely from adjacent logs.

Third candidate XIP 4245196 bytes SHA256
a44414037a3d7f0a5b7e0e60c8bda92e59e2e0c4d387588e6f80138b23e97acb
delta 1cfe091529fb713134eef0c340b6508ca52506b5968f2cfc8b164d6d53e3ec31.
DTB unchanged. Strict checkpatch and incremental build PASS.
Original XIP SHA256 5fe191d8e189a229f68848791bdb22b851b1b1922ca3f4b0a150030ba0f406ed
matches Orion s31-ctucanfd-qa-20261126/arch/riscv/boot/xipImage.
Corresponding vmlinux addr2line: EPC/RA anon_vma_clone,
then anon_vma_fork, dup_mmap, copy_process, kernel_clone.
This locates the exception in process creation; no root cause
inferred. Original retry UART SHA256
fb0b6488cd252b2249c0d1b8b1302ec185c13f1c6bc12aee7d98b63fa27018e3;
fault UART de8707813b56fb9c430551b5442f448cb88bdde5b8dae8d8f07a8497f09ccd58.

Third attempt: first actual analog read returned completion
ret=0 status=00c20866; no BUSY or WR bit, command echo 0866.
The original fixed 0xc1 assumption refused a legitimate 0xc2
read and retained the entire prepared journal. Candidate rc1,
exact two spans and five slots verified, original runtime reset
PASS, UART free, FINAL_STATUS=1, elapsed151.17s. No RF operation.

Pinned regi2c_bbpll.h defines UDF bit4, OVF bit5, END bit6,
LOCK bit7 in register 8; lower nibble not defined there.
Do not infer a meaning for bits3:0. Fourth candidate accepts
only CTRL echo 0x0866 with data high nibble 0xc, all other
bits outside bits19:16 exact. Preserve full actual returned
word as expected latch, compare exact after every command,
selector restoration and expiry. Does not require a constant
unspecified nibble across independent commands.
Mock reports varying values; tests cover 2 cycles, 6 grant
boundaries, 17 negative conditions, all 16 valid data values,
32 single-bit flips, normal and ASan/UBSan PASS.
XIP 4245196 bytes SHA256
640d275a311a133a222ac9a2eb7271db07057418239db1f30cdd43aad29e5975
delta 834067b0f338e2c1e1ef70e5c5ad52d6844922e360a0f00a2e408b7e47eb8c27.
DTB unchanged; build/checkpatch PASS.

## Qualified fourth candidate

Linux 95205b5002f7ab4b72545a1b4ec638103fe3022f.
Two independent physical PREPARED generations, 18/18 clock
steps verified each, two fixed reads per generation, all four
CTRL1=00c10866, data=c1. CONF1 restored exactly 0x2d both
times. Second generation initial CTRL1 retained prior result;
no replay. Expiry verified exact post-transaction sample.
Service at 1025ms and 1007ms, cumulative SAR checks 386/711.
Both returned IDLE, journal empty, concurrent starts EBUSY.
ABI test both harts, PM veto, clean unbind, LP/PAU restore,
same boot ID, runtime rebind refusal, no screened faults.
Candidate rc0, S31_RUNTIME_BBPLL_FOUR_READS_PASS.
No writes to an analog slave, no full PHY RF calibration.
Evidence of prior failures and separate restore retry replicated
with verified manifest at linvora-dev runtime-analog-04/evidence-earlier.
Archive SHA256:
5345dc2486fa6e5d4a2f68b33749ac1201fc16798620bc1463331bcd5f0a3d69.

Next: actual critical callback implementation/ABI, controlled
vendor execution and shutdown contract; fixed read is not
general ROM parallel/burst or RF permission.

Fourth candidate rc0; both exact original erase spans and all
five flash slots verified. First restored boot encountered another
original kernel Oops in init, CPU0, EPC c00a1de2 badaddr 00000004,
load page fault; exact corresponding ELF resolves vma_last_pgoff,
__anon_vma_interval_tree_augment_propagate. Final bench status97
(runtime confirmation failure, not candidate failure or flash
verification failure). These two original-image Oops occurrences
make baseline boot stability a separate open issue; no cause
proven, including DMA or residual peripheral state.
Separate restored reset retry also produced an original-kernel
Oops (esp-example-tar CPU1, EPC c0323e0e, RA c00af124,
badaddr 02100702). Serial probe interrupted after confirmed
Oops (130), no flash activity. This is not a successful runtime
rollback. Preserve the two failures even if a later reset succeeds.
Baseline boot must be requalified before further radio flashes.
Final separate reset without reflashing passed: original runtime,
both harts and eth0, no screened kernel fault in that boot.
restore-last/status=0, UART free. Original boot stability
remains unqualified despite successful final recovery.
Fourth candidate and reset evidence replicated with verified
manifest in runtime-analog-04/evidence-summary, archive SHA256
764c1177a19e8dce25faf7b152e5c3713dfbe9280c230e21620506115e122f55.
