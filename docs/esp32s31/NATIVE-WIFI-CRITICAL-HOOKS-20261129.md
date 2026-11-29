# CPU-only PHY critical hooks and baseline boot requalification

Continuation of NATIVE-WIFI-RUNTIME-BBPLL-20261129.md.
Linux radio HEAD 95205b5002f7ab4b72545a1b4ec638103fe3022f unchanged.
No flash writes, RF calls, analog commands or vendor execution in this round.

## Original baseline, not the radio candidate

Orion s31-baseline-boot-20261129: five explicit RTS resets of the
unchanged original image, same attached peripherals. Results 0,0,1,0,0;
third boot fault detected at 2.263573s, probe stopped immediately.
Both harts, eth0, CramFS and screened dmesg passed in the other four.
Final boot PASS, UART free. This confirms intermittent failure
without executing any new radio code between the resets.
The original image is Linux 9b41c9c5df88ed883b05662187e431bb3452e491,
XIP SHA256 5fe191d8e189a229f68848791bdb22b851b1b1922ca3f4b0a150030ba0f406ed
from the lab-v1 manifest. It predates the early DMA alignment correction.

Independent pre-existing evidence in Orion s31-dma-alignment-20261127:
baseline-screen.log: warm 5 PASS/1 Oops, ROM_RTS 6 PASS;
candidate-screen.log: warm 6 PASS, ROM_RTS 6 PASS;
restored-screen.log: warm trial1 panic and recovery Oops.
Candidate 047a032ddaeb1b6c8354b6fa5aeb0ffe48db0b89 has original
9b41c9c5 parent and only the 13-line dma-noncoherent.c change.
XIP SHA256 a4ba9b2a004da5c407f0eba5cdbddf6bc4eafc250b91179329099538f7091338.
It retains 64-byte alignment before slab/SWIOTLB decisions,
rather than letting early setup reduce alignment to one byte
before the late S31 cache provider registers. The same source
change is already in radio HEAD as 68bee8b8f52f05ecc472effa3bb90201d056c4ef.
Exact diff of arch/riscv/mm/dma-noncoherent.c between 047a032d
and radio HEAD empty; hardware log of successful radio candidate
reports 64-byte alignment. Original boot log lacks that marker.
This is strong comparative evidence, not proof of the specific
root cause of every VMA fault. Do not label old image fully stable.
Next hardware gate: requalify the already measured DMA-corrected
non-radio image as recovery baseline, retain original rollback
and exact slot hashes, then run CPU-only target callback probe.
No new flash or baseline promotion made in this round.

Raw UART logs retained privately on Orion. Summary replicated
and verified in linvora-dev phy-critical-hooks-01/evidence-summary.
Archive SHA256:
56aaccbf0dca8390e383f597b3c4e451fd5844a7ca44d11b32781881db9d6665.

## Critical callbacks

Independent resources/radio-phy-critical.c/.h, with explicit
thread-local CPU-only test scope. Existing process-private robust
ERRORCHECK mutex serializes both families. No nested acquisition,
cross-family exit, foreign owner, or scope exit while held; abort
on misuse or detected owner loss. Cancellation must be disabled;
no signal, ISR or post-multithread-fork use. Scope is not a hardware
grant. No integration with kernel journal or RF authorization.
The exact pinned SDK phy_init.c implements uint32_t phy_enter_critical(void)
returning zero and void phy_exit_critical(uint32_t level); SDK ignores
level, this restricted test rejects nonzero. Separate I2C weak hooks
have a provisional void(void) shape from prior archive disassembly;
no vendor token consumption observed in four direct call pairs.
Full ROM callback graph/nesting still needs qualification.

Reproducible script build-radio-phy-critical.sh checks pinned
SDK source and pinned private relocatable vendor closure.
CPU-only test executable contains no RF entry or close_rf.
20,000 protected increments across two threads, 12 expected
SIGABRT cases (scope misuse, nested and cross-family operations,
wrong token, foreign exit, owner loss), normal and ASan/UBSan PASS.
RV32 ELF32 single-float static link, four strong symbols, no
undefined symbols, no real RF entry in test binary. RV32 binary
compiled but not executed on board or emulator; no claim of
target SMP success for the hooks. Prior BBPLL and calibration
ABI physical tests remain distinct.

Offline ld -r --no-relax links private exact pinned closure
with service and new callbacks: all four symbols strong,
four CALL relocations for each I2C hook (8 total).
No executable produced from this real vendor closure.
SHA256 closure-overridden.o:
6b5fc17801fc6c47df50cda6dcf562a18a63c3e6f8a0a170af0917e26b5adcf3.
Reproduction run private phy-critical-hooks-01/repro-01;
test-rv32.gz SHA256
7f46485a780c1d9a4530216fd678e73c5396fccf71c013fcb4ee186eeb793ed8.
Different absolute source paths can affect executable digests.
No proprietary archive, object, raw log or binary committed.
Direct implementation, no Codex run this round.
