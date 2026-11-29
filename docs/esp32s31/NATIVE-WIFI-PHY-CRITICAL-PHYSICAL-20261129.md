# Physical PHY critical hooks, corrected recovery and shutdown audit

Continuation of NATIVE-WIFI-CRITICAL-HOOKS-20261129.md.
Linux radio HEAD 95205b5002f7ab4b72545a1b4ec638103fe3022f unchanged.
Codex read-only review attempted with timeout300; usage limit,
exit1 6.97s; no review result. Direct implementation and audit.

## Corrected recovery baseline

Orion s31-dma-recovery-requalification-20261129.
Existing non-radio candidate 047a032ddaeb1b6c8354b6fa5aeb0ffe48db0b89
from s31-dma-alignment-20261127, no new compilation. Original image
9b41c9c5df88ed883b05662187e431bb3452e491 had reproduced boot faults:
4/5 pass. This candidate differs by the early DMA cache alignment fix,
already included in current radio kernel. Original image remains archived.

Candidate XIP SHA256 a4ba9b2a004da5c407f0eba5cdbddf6bc4eafc250b91179329099538f7091338,
4294412 bytes. Preserve original bytes beyond XIP from verified
4325376-byte rollback span (including FF padding). Corrected extended
span SHA256 0446bb3cd8675452b53a780b7cd2d0751a7147d2796fa7951c5349ba27a47baa.
Only kernel slot changed, original DTB, SPL, FIT, rootfs untouched.
Original and corrected five-slot hashes and exact extended span verified.
Five explicit RTS resets, five distinct boot IDs, all 5/5 PASS:
both harts, non-F ISA, CramFS, eth0, vendor cache ops, retained
64-byte DMA alignment, attached Kingston USB enumerated, screened
dmesg after settling. Recovery manifest published privately alongside
exact corrected span; status0. Original lab-v1 manifest and all
backups left unchanged. This establishes a better recovery candidate,
not statistical proof that all kernel faults have been eliminated.
No causal claim beyond comparative evidence.
Verified evidence archive SHA256
0bbdc493c92923840a18acfe2db925e7f51274c3ec3fe923ba75341f9e6b6943,
replicated at phy-critical-hooks-01/review/recovery/evidence-summary.

## Physical CPU-only callbacks

Orion s31-phy-critical-runtime-20261129.
Reused exact previously qualified F-only kernel (no rebuild)
XIP SHA256 640d275a311a133a222ac9a2eb7271db07057418239db1f30cdd43aad29e5975,
DTB 54d929a548f3b34f62f13f0b173ad0b04cc1edaded24a066a55e010cdc6f71d0.
Candidate rollback adapted to the new corrected extended kernel span,
original DTB span, and corrected five-slot reference; both baseline
spans verified before writing. CPU-only callback test artifact
test-rv32.gz SHA256 7f46485a780c1d9a4530216fd678e73c5396fccf71c013fcb4ee186eeb793ed8,
stripped SHA256 1106db4d0a94c14bca2885604a112b0e8be879d1b856b9393ab621838303e394.
Target RAM upload digest checked. No real RF entry linked.
All 20,000 protected increments from two affinity-pinned threads
and 12 expected negative cases PASS; both harts, smp=1.
Test ran outside clock hold, not during vendor execution.
Prior restricted owner, two runtime holds, four fixed BBPLL reads,
calibration ABI both harts, PM veto, clean unbind and LP/PAU restore
regressions PASS. Candidate rc0. No new vendor RF call.

## Shutdown contract

New wifi-phy-shutdown-audit.py, pinned exact closure.o and SDK caller
SHA256 checked. SDK last-modem branch performs close_rf, TSENS off,
hop helper, then common-clock disable; other conditional retention
and PLL tracking paths not implied in this scope.
phy_close_rf contains conditional temperature read and conditional
critical region calling frequency-disable, RF power-down, BBPLL
cal and two analog writes; it may skip the latter branch depending
on parameter state. Return alone cannot prove completion.
phy_wait_freq_hw_hop_done tail-calls phy_wait_freq_set_busy_new.
The latter reads 0x2010d800 and 0x20100030, ignores the loaded values,
returns zero; no software poll, branch, mask or explicit status test.
Whether the bus reads have hardware completion/ordering semantics
is not established. These two new apertures are not physically
qualified; no speculative MMIO read. Do not equate return with RF quiet.
Offline exact instruction and call-order checks PASS, 3/3 mutation
refusals. Private review/shutdown-audit.log and closure.dis.
Next identify documented TX/RX and autonomous frequency/analog
activity state, require independent quiet predicate before clocks
can be unwound; actual RF activation remains blocked.

## Official init data preflight

New build-phy-init-data-preflight.py compiles pinned SDK original
phy_init_data.c against exact pinned public data header and
init-data header. Dependency-only shims, retention excluded.
No real RF entry linked or executed. Host and RV32 object data
equal for three test CONFIG_ESP_PHY_MAX_TX_POWER values 0,10,20.
All 128 bytes, first two bytes 01 00, final byte 51,
power-sensitive range 2..19 (18 actual table bytes; header's
PHY_TX_POWER_NUM=14 must not be generalized). Monotonic clamp check.
No operational TX power, region or board-specific regulatory
profile chosen. Data-only compile fixtures private, no copied
SDK data committed. Private review/init-data.log and init-data-01.
S31_PHY_INIT_DATA_HOST_RV32_MATCH 3/3.

Remaining: trusted board-specific factory MAC and regulatory init
data, actual hardware grant coupling to vendor callbacks, ROM/MMIO
execution mapping and bounded shutdown proof. No scan or RF calibration
yet. No upstream change.

Final rollback to corrected recovery baseline:
RESTORE_EXACT_TWO_SPANS_PASS, RESTORE_ALL_SLOTS_PASS,
KERNEL_LOG_NO_MATCHES, RESTORED_RUNTIME_PASS, UART_FREE,
FINAL_STATUS=0, elapsed202.42s.
Verified evidence archive SHA256
7b3a549d0bd55cb21acea2087fc010f84bba71844056524f30e7f9b8c5706227,
replicated at phy-critical-hooks-01/review/physical/evidence-summary.
