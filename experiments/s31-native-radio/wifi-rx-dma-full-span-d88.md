# D88 — full-span RX DMA observation (2026-12-08 UTC)

## Scope and preflight

Baseline Linux D78-B `49a9d9cbd17852ac7d29ef232bf55ef32a74cacf`;
BSP D87-A `b14ed6e1ae1c8d643976ce985bb5e7152059b751`.
D87 reference trace remains NO-GO; no new MMIO configuration,
RF/AGC/PBUS/tracking, association, active scan, deliberate TX or upstream PR.

Broad D88-A Codex audit returned no verified causal prerequisite.
D88-B source-only Linux DMA audit timed out (124), but its independent
executed cases reproduced real observer limitations: a write at offset
128 was invisible to the prefix-only sample; an owner/length update
between samples failed the existing geometry guard; a stable update
passed; a changed raw NEXT did not change the D78 evidence label.
Historical D78-B raw NEXT/LAST/EVENT were zero before and after;
the old evidence is retained unchanged.

## D88-C implementation

Four 2216-byte buffers, each observed previously only at offsets 0–127.
Add a bounded byte-read-only count of nonzero bytes at offsets
128–2215 (2088 bytes/buffer, 8352 bytes total) at each of the existing
three CPU snapshots, using READ_ONCE under the existing dma_rmb.
No new register or memory configuration, no DMA write, no new
hardware pointer following, no changed descriptor layout or DT,
no changed lease or local 4 s deadline.
Keep existing 128-byte detailed records, legacy evidence classification,
geometry/guards and reverse sequence. Tail mismatch does not gate
rollback. Emit four count-only records after successful inverse;
do not log tail bytes or change legacy parser interpretation.

Equal nonzero counts do not prove equal bytes.
Before=0 and any post nonzero is evidence of a change from the
sampled zero baseline (a/b count disagreement is inconclusive as
to stability); before nonzero is inconclusive. Before/a/b all zero
is a negative observation at the three snapshots only — it does
not exclude writes of zero, transient changes, a bus issue, or PHY
reception. No native beacon unless an actual frame is decoded/validated.

Code supplied by Codex implementation session, timed out 124 after
patch/tests; independently checked exact diff and built. Exact extracted
sampler test exercises *every* tail offset in every buffer and checks
descriptor/prefix isolation, full count, differing post counts and
nonzero baseline; ASan/UBSan PASS (leak detection disabled as normal).
Four-row validator rejects count/order/grammar/range/classification
and unsuccessful-restore transcript mutations.
New test `test_d88_tail.py`; validator `validate_d88_tail.py`.
D68 exact nested model additionally asserts tail report only upon
successful restored path. Legacy parser and existing historical
artifacts unchanged. Strict checkpatch 0 errors/warnings/checks.
Incremental Linvora RV32 XIP build PASS, image SHA256
`126911be8b84d4823c4fe3727ca38463b749b5c9e5e9ad7d4a41e968f3ece5d6`.

## D88-C physical result

Kernel `14e3401056b7b9be0332a72f280b6a3699ce7dd5`.
128/128 previous optimized and ASan/UBSan model markers retained;
all focused D68–D78 parsers/model checks, 15 reference-parser cases,
and D88 exact sampler/parser test passed. No missing/added legacy markers.
No DT change; 59 KB delta package reconstructed on both hosts.
Package SHA256 `bbf1525a3478d81d9b536af0b69d474635b0a9cfdb735a697968f196356c14eb`.
Candidate full SHA256
`071f034b379e5e24c153bc1f22c01602e13989114ba2373fbe43e858c0d3ef1e`.

| CPU-sampled field | Before / after A / after B |
|---|---|
| buffer 0 tail nonzero | 0 / 0 / 0 |
| buffer 1 tail nonzero | 0 / 0 / 0 |
| buffer 2 tail nonzero | 0 / 0 / 0 |
| buffer 3 tail nonzero | 0 / 0 / 0 |

All four descriptor controls and first 128 bytes per buffer unchanged;
NEXT/LAST/EVENT zero before and after. MPDU=0 and BRX_ERR=0.
Hold requested 200000 us; effective enabled window 424840 us.
D75 BB=0/2/0 diagnostic-pass and exact D73/D72/D71/FE inverse,
MAC disabled verified, analog restored, DMA allocation pinned.
Independent D75/D78/D88 replay from terminal-dmesg on Linvora
returned ZERO, BRX low10=0 and all twelve tail counts zero.

```text
D88_DMA_TAIL_DIAGNOSTIC_PASS rows=4 counts=0/0/0,0/0/0,0/0/0,0/0/0 RX=UNVALIDATED
```

This closes a real observation gap, not a radio configuration defect.
No nonzero byte seen in any sampled full buffer; no native beacon.
No PHY preamble, LO lock, RF silence or DMA idle/consumption claim.
No speculative writes; no reason to repeat D78/D88 unmodified.
1538 independent reference beacons, 0 monitor kernel drops.
Full candidate digest passed, original 16 MiB flash restored and
verified SHA256
`552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`.
Runtime, UART_FREE, monitor cleanup, managed channel 7,
launch/bench/final status 0. No new MMC functional qualification.

25/25 evidence files verified W510 and Linvora. Archive SHA256
`799ab7edaa4e83e777ef38a1f2945ec0b92fdbc9dc0c7446a9a29cde1c020ccf`.
Private W510 `qualification-20261204/d88-tail`; Linvora
`wifi-first-20261127/d88-rx-path`.
Do not publish raw UART/network identity or vendor files.

Next: independently establish whether the Wi-Fi DMA master can
access the exact physical SRAM allocation, including S31 bus/PMS
permissions, or a separately qualified PHY lifecycle prerequisite.
The CPU-visible coherent allocation and unchanged cursors alone
do not establish the MAC's effective bus access. D85/D87 gates
still apply. Do not copy opaque calibration or program RF fields
without source-backed access and inverse. No upstream PR.
