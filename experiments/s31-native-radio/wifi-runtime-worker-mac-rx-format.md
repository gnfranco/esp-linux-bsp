# D62.1: qualify the vendor RX format preparation
D62 refused safely at the format gate on W510: both reads of
`2010407c` were `1000000c`, and both reads of `20104098` were
`00280100`. CSI bit23 was clear. All four D61 checkpoints (24 pairs,
117 joint guards) passed, but no D62 store was attempted. Full flash and
original runtime restoration passed. Archived evidence SHA-256:
`a902da64aabd8773d37211a6d1b6ffd9258652d5685e62c2b2b97079984b14ca`.

Apply `wifi-runtime-worker-mac-rx-format.dtso` after the D62 overlay.
The default-off property requires D62 and keeps its original refusal
behavior unchanged unless present. Both format words must initially
match the exact observed baseline and remain stable. The private
`mac_rxbuf_init` section is identical in both cached versions
(SHA-256 `6c5563feddba99a0106c1cecb3a4d8627b18f183fcd8a2aa1bbbcaada1977048`).
It clears the low byte of `2010407c` before publishing base,
after programming the window fields.

D62.1 inserts a single guarded format store between D62 stores 2 and 3:
`2010407c: 1000000c -> 10000000`. It preserves all high 24 bits, the
CSI word, the existing c70 high field, and all other original joint
guard invariants. It requires two identical exact readbacks and performs
the guarded fixed CPU descriptor comparison again before exposing base.
Unexpected format, drift in any field, failed readback, grant loss or
deadline failure terminates immediately; no inverse or retry is issued.
No RX enable, TX/PA, FE, clock or response writes are added. All
claims/DMA remain pinned until external reset as in D62.

The extra store is logged as
`S31_MAC_RX_FORMAT_STORE addr=2010407c from=1000000c to=10000000`.
The separate format journal reports
`S31_MAC_RX_FORMAT outcome=prepared attempted=1 verified=1 expected=10000000`
on success. The D62 four-store journal is unchanged; the physical
sequence has five total writes. A successful command clear establishes
neither DMA idle nor receipt of a frame.

## W510 silicon result — 2026-12-05

PASS: 53 extraction groups in optimized and ASan/UBSan builds
(106 markers, 32 D62/D62.1 cases per configuration). Native build had no
warnings or errors, strict checkpatch 0 errors/warnings/checks, maximum
measured trial frame 1248 bytes under the 1280-byte build threshold.
All earlier physical checks, including D61 24 pairs and 117 guards,
passed again.

The five journaled stores were:

| Order | Address | Value |
|---|---|---|
| 1 | 20104c68 | 000fffff |
| 2 | 20104c6c | 00000004 |
| 3 | 2010407c | 10000000 |
| 4 | 20104084 | 2f034000 |
| 5 | 20104080 | 0005b001 |

The exact format correction was verified. The CTRL pair was
0005b000/0005b000; next 20104088, last 2010408c and event 20104c48
each returned 00000000/00000000. Four reload writes plus the single
format write all verified; polls=1, rx=disabled, armed=0, pinned=1.
Both fixed descriptor comparisons passed. MAC clock journal
attempted=2 verified=2 restored=0; terminal reset-required marker
observed. No claims of DMA idle, descriptor consumption, RF silence,
automatic response suppression, synthesizer lock or S31 frames.

Full candidate and original flash digest checks passed; the original
Linux runtime returned with eth0, both CPUs online and UART free.
External USB storage was not tested. W510 host managed connection
remained channel 7. FINAL_STATUS=0. No publication.

* Candidate full SHA-256: `85cc78ad627cade2a512fda5d67189f995120c57bf0e366161e0eae2b73ce397`
* Original full SHA-256: `552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`
* xipImage SHA-256: `c5586d1a723da35016312519294940a1646cbdd197e51f1a6b45208abd0123ed`
* DTB SHA-256: `10d6564d9e6e2c368d278048a8e9422a849506cd6e793276364c17d2f781861d`
* W510 evidence archive SHA-256: `5d490d1722a095f8dbe58686c7effe24af269d6466dc38f79bbd512a2efed1b0`

Private research path: runtime-worker-mac-rx-state-62.1. Next isolate
a bounded MAC-only RX enable/inverse with both FE force-off fields
still guarded, then separately qualify a receive-only RF path and
actual descriptor delivery before claiming a Wi-Fi frame.

Kernel checkpoint: `ba8164987bbdd9486a9688b1cefa4fba4dea2e9a`.
