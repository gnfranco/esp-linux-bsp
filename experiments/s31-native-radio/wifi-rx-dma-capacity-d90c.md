# D90-C native RX DMA capacity-only experiment

Kernel base `14e3401056b7b9be0332a72f280b6a3699ce7dd5`, BSP base
`3013b94980b62cc7367bd296d7316cf84f91aa42`. The uncommitted changes
implement the [D90-B capacity gate](wifi-rx-dma-capacity-d90b.md).
The [D90-A early gate](wifi-rx-integrated-lifecycle-d90a.md) remains NO-GO.

D82 UART witnesses configured static RX capacity of 1700. The receiving
reference allocator's final postpass establishes source-derived initial
size and length of 1700 after allocating 1704 bytes. The base publication
leaf was traced directly, with other indirect publication paths still
open. These observations establish a capacity differential and leave its
effect on native RX unresolved.

## Implementation

- The D90-C overlay adds only the boolean `esp,phy-rx-dma-capacity-1700`.
  Apply it over the complete D78/D75 RX profile on the D88 kernel
  baseline. The existing transitive profile checks run before IRQ routing.
- The worker selects 1700 or the default 2216 at registration. Allocation,
  MAC-on sampling and reload comparison use that capacity, including
  nested guards. The legacy builder API still produces `0x822a08a8`.
  The opt-in changes the initial descriptor control to `0x81a906a4`.
- Four descriptors, 2216-byte backing stride, full allocation, pointer
  layout, owner bits, zeroed buffers and D88 full-span observations
  retain their baseline behavior. All MMIO, RF settings, barriers,
  timing, rollback and pinning follow the existing path.
- Post-window geometry requires the exact selected advertised size,
  length at most that size, stable post samples and exact buffer/next
  pointers. The D90-C parser explicitly selects that geometry and
  requires both D78/D75 evidence and D88 tail records. Historical
  parser entry points continue to default to 2216.

## Verification

The D65–D90-C Python parser suite passed 32 tests and the D68-C reference
parser passed 15 cases. The new tests cover cross-profile rejection,
1700/1701 boundaries, descriptor mutations and required D88 tail records.
Both worktree diffs passed whitespace checks. The kernel diff passed
strict checkpatch.

The exact extracted worker harness retains all 128 D88 baseline
markers in optimized and ASan/UBSan runs. Four added markers
(two each for profile admission and nested RX) bring the total
to 132. Focused legacy QA rc=0, full QA rc=0. Independent
header test passed optimized and sanitized at both pool boundaries,
rejecting unsupported sizes without partial output. The extracted
D88 model checks the exact 1700/1701 bound, full backing range,
pointer and size drift and post-window stability.

Incremental RISC-V XIP build rc=0; input diff hash
0c183e4169ff22e6ca2e6eb90e3cc27bf2e0d808d414e8b43cb03b2d685308ca,
verified unchanged after the build. XIP SHA256
a22e9a4a4bd7f804fb8e935c82da22d073f73f9f9b69011acb0a4f8ea37753c4.
QA log SHA256 953353e05d096d242aa51b1b27d225169b7ea97ca684c1da4afd781e4afae08a;
model log 1d25d82ab9179fb0e19a52b2357d28e74fc0938b797bc437bc9820b4521858de.
The initial Codex implementation timed out (124); changes were
independently reviewed and tested. No new MMIO or RF writes.

## Reference publication closure

A separate read-only Codex audit rc=0, log SHA256
c3cc6832423b99bcc590ea984ee3b0661977dd7db31afeb7c0cfa083fce2bfe6,
traced the pinned D82 ELF and matched ECO0 ROM. First-start order:
postpass, PM/coexistence setup, sleep lock and Wi-Fi clocks, PHY
and coexistence enable, MAC reset (last-descriptor-reset software
flag and RX disabled), ROM ic_mac_init, chm_init, interrupt setup
with hal_init, mac_rxbuf_init publication, mac_last_rxbuf_init,
chip_enable policy then ic_enable_rx. The ROM ic_mac_init and
mac_last_rxbuf_init are MMIO-only leaves, not descriptor writers.
No intervening mutation of descriptor fields was identified;
nested PM/coexistence, PHY/channel and callback paths remain open.
Confidence high in publication ordering, moderate in unchanged
descriptor fields all the way to first enable. This is not a
physical descriptor readback. The smaller advertised capacity
is bounded by the unchanged 2216-byte backing and existing
guards, making it a justified single-factor experiment without
requiring an exact vendor allocation reconstruction.

## Physical candidate provenance

Device tree semantic diff is exactly the added opt-in flag.
Package SHA256 adeaefba0fa20273535c387746bc22be589b828106e670c8cffc35a0c76d1416.
Candidate full 16 MiB SHA256
6c75ff22faabf50294bf47af538c6058f21c1782cd9707c6fb2df8ac1c57d974.
Original full 16 MiB SHA256
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.
The W510 reconstruction and package/span checks passed before
the guarded physical trial; result must be recorded separately.
A changed descriptor or counter alone does not establish a frame.

## D90-C physical diagnostic result (2026-12-09 UTC)

W510 candidate verified as a full 16 MiB image before boot.
Physical owner transcript D90C_CAPACITY_1700_PHYSICAL_GEOMETRY_PASS,
D75 and D88 guards passed. Allocation base 0x2f034000; all four
initial/post descriptor words 0x81a906a4, unchanged full pointers
and NULL tail. Owner still hardware-owned. All four 128-byte prefixes
and all 2088-byte tails zero before and after (two post samples).
NEXT/LAST/EVENT zero before and after; MPDU low16=0 and BRX low10=0
with valid pre/post guards. Hold 200000 us, elapsed 426426 us,
disabled_verified=1 analog_restored=1 pinned=1. The original D88
comparison has identical zero observations with control 0x822a08a8.
Thus the advertised capacity-only difference is not sufficient for
first RX; no native frame and no causal conclusion about RF or DMA
access. Do not replay an unchanged profile.

Next source target: separately classify the omitted startup work in
hal_init, especially mac_last_rxbuf_init and RX policy/reload setup,
against the native D62/D63 inventory. The directly inspected
mac_last_rxbuf_init leaf programs six register groups and RX format;
its effects on filtering and RX delivery need qualification. Do not
copy raw register tables. Continue early PHY/BB initialization and
calibration prerequisite work; D90-A bit28/reset NO-GO stands.

Full original flash digest PASS, restored Linux runtime with eth0 and
CPUs 0-1 online, UART free; monitor removed, W510 remains associated
on channel 7. FINAL_STATUS=0, bench and launch status 0. External
monitor saw 2984 beacons, zero kernel drops. USB external storage not
tested. W510 evidence 25/25 hashes verified; archive SHA256
8241f0f300e942cf6ba69c11a41b996e2c5aba88d7940f6c7cff3e83eca0f5fe;
terminal-dmesg.log SHA256
583d0f5173b3bc668f415887f7a24f1cc7a6796e01dce3777cbc5cdf89a40fc9.
Private W510 path ~/source/esp32s31-bench/qualification-20261204/d90-capacity.
Qualified kernel checkpoint bafee86b626ce5b9d086d8270e1dcddd495d25ee.
No upstream PR. No native beacon or functional RX PASS.
