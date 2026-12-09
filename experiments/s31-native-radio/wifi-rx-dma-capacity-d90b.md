# D90-B — receiving reference DMA capacity correction (2026-12-09 UTC)

D90-A identified that the native descriptor capacity is derived
from an intermediate vendor allocation rather than its final
advertised capacity. Focused Codex read-only follow-up timed out
at 180 s (rc=124, stdout empty). Partial source findings were
independently verified with the exact D82 receiving ELF, the
pinned SDK and preserved reference UART. Private stderr SHA256
7a9f5c842d63f27faa77df529d85a72ea8dca93b15fe476913e5b9da0ec304be.
D90-A full report and audit rc=0 are separate. No claim of
completed independent Codex review for D90-B.

## Proven source discrepancy and physical configuration witness

Reference ELF SHA256:
e0c28af7a4f3c3a441d3fd0f6e9bbe2e20ccfdfdfce09ffc1b9960a2cbc39a17.
Its app_main initializes the 160-byte wifi_init_config_t to
zero, populates default fields and leaves +88 (csi_enable)
zero. The SDK struct and reference config confirm CSI disabled.
wifi_menuconfig_init copies +88 to g_wifi_menuconfig+24.
pp_attach writes 1700 (0x6a4) to pTxRx+1036; initialized
TxRxCxt+0x40c also contains 1700. wDev_Rxbuf_Init overrides
that field to 0x8a4 (2212) only if g_wifi_menuconfig+24 != 0.
The receiving D82 UART independently confirms:
`Init static rx buffer size: 1700 (rxctrl:64, csi:512)`.
This is the actual configuration of a receiver with validated
beacons, not a new experiment or a direct physical descriptor
readback.

wDev_Rxbuf_Init allocates configured size +4, sets both
14-bit descriptor fields to the allocation size during the
initial loop, then on successful complete list allocation
reduces the size by 4 and sets initial length equal to the
reduced size. It places software canaries at the first word
and at the reduced-size offset, and preserves full buffer
and next addresses. The final owner bit remains set and the
last next address is NULL. mac_rxbuf_init directly publishes
wDevCtrl list base and programs MAC window/format; no size or
length change in that leaf. ic_enable_rx sets CTRL bit31.
hal_init and wifi_hw_start also have other calls, including
indirect paths; an exhaustive proof of no further descriptor
mutation before the first internal RX edge was not completed.
Do not claim live final descriptor capture or prove hardware
requires the software canaries.

| Quantity | Current native D88 | D82 source-derived CSI-off initial list |
|---|---:|---:|
| allocated bytes per buffer | 2216 | 1704 |
| advertised size | 2216 | 1700 |
| initial length | 2216 | 1700 |
| control with owner | 0x822a08a8 | 0x81a906a4 |

CSI-on source branch would allocate 2216 and advertise 2212
(0x822908a4), not 2216. The D46 report described the
intermediate allocator state. D62.1 already requires
CSI-off format bit in the native MAC. This strengthens the
case for a separate, one-factor advertised-capacity experiment.
It does not prove that the discrepancy blocks RX, DMA access,
descriptor fetch, or PHY detection. No new MMIO or RF activity.

## Proposed D90-C implementation gate

Prioritize the descriptor-capacity correction for host implementation
before attempting risky BB gate writes. Keep legacy default exactly
unchanged. New experimental opt-in only on the complete qualified
RX profile: preserve all four physical allocations, 2216-byte stride,
SRAM placement, descriptor pointers, finite list, DMA masks, existing
barriers, leases, local deadline, TX isolation and inverse. Change
only advertised size and initial length to the source-backed
1700. The larger backing allocation is intentionally retained to
isolate the advertised field, not a claim of exact vendor allocator
replication. Do not copy software canaries into the diagnostic zero
baseline or change the RF/MAC configuration; if subsequent source
closure identifies a hardware requirement for canaries, treat it
as a separate hypothesis.

All three s31_rx_dma_build callers must use the same validated
capacity in that profile: allocation, MAC-on sample and reload
comparison. Keep existing API/legacy models or a legacy wrapper.
Post-RX geometry must compare the unchanged advertised capacity
and bound length by that capacity, not backing stride. Retain
exact buffer and next checks, before/after stability and pinned
allocation on uncertainty. Fail closed if capacity is inconsistent.
D88 still observes the full backing extent; no tail count should
block rollback. Historical validate_d65 and descendants hardcode
2216 and must not silently accept the new profile: use explicit
profile admission and positive/negative parser checks, preserve
all historical defaults and 128 baseline markers. New tests must
exercise 1700/2216, bound 1700 vs 1701, exact pointer/stride,
legacy 0x822a08a8, new 0x81a906a4, invalid capacity, profile drift,
and all previous fault and rollback paths. No arbitrary user size.

Before physical GO, close remaining reference publication path as
far as possible, obtain independent implementation review, full
focused/regression QA and incremental XIP build, and document why
the capacity-only change is safe even if it is not causal. Test
only against D88 with identical RF settings, clocks and hold.
A frame requires owner return, coherent stable bytes, validated
802.11 beacon structure and channel/provenance; a changed counter
or descriptor alone is not success. No physical GO or patch
claimed in D90-B; no further same-configuration D88 replay.

The D90-A early gate remains NO-GO for writes/reset because
reset-domain, prior BB state and transient TX isolation are
unqualified. Gain/DC/IQ lifecycle remains absent; do not copy
calibration blobs, opaque indices or alter permissions.

No new native beacon. Kernel unchanged at 14e3401056b7b.
W510 not flashed or operated in D90-A/B; original D88
qualification and restoration remain baseline. No upstream PR.
