# D65 reception attempt — preliminary, requires D64 physical pass and review

D63 proved MAC bit31 transitions over the finite descriptor list, with both FE force-off fields, but never together with the previously qualified D59/D60 analog RX state. D64 measures additional TX/response-related registers at before/active/after without releasing either FE force field. The independent physical RF silence/LO lock question remains open.

A next narrowly bounded experiment can combine the existing guarded RX-only PBUS journal plus RX clock and AGC sequence with the finite D62.1 list, under exactly the D59.1 physical active context FE=4080ca50, PA raw words 01017e00/00040000 (TX masks in words[3] low9 and words[4] bits17:9 zero), CLK_CONF1=001be7ff, BOTH FE force-off controls unchanged and TX clocks off. This is a debug analog override already qualified separately; it is not the normal MAC RF release, and must not be reinterpreted as proved TX/RF quiet. No release of TX force, no TX queue, response or PA writes, no speculative RF tuning. Existing D63/D64 profiles stay unchanged, opt-in and terminal. If the combined context permits a finite RX attempt, observe only fixed CPU offsets, never raw next/base pointers. Disable MAC before inverse PBUS/clock operations if complete guards permit; no retry or speculative inverse on uncertainty, pin until external reset. Use a short bounded observation window (e.g. 200 ms, no unbounded polling), no association/probe requests. More conservative first attempt can check descriptor metadata only, then copy consistent finite buffer snapshots after successful guarded disable without assuming DMA idle. A change to fixed owner/length and payload must be reported as raw evidence, not automatically a beacon. Preserve both snapshots, validate bounded geometry, derive frame offset and FCS policy from independently corroborated ABI before decoding. A verified on-channel beacon gives actual evidence of RF receive, stronger than stale CAL DONE.

Production sniffer mode is another candidate dependency: both cached SDK hal_sniffer_enable set bit17 at 201040e4 and clear mask 38f in ordered RMW (entry D57 e4=0001e7c0, forward 0003e440); disable helper sets those mask bits rather than restoring the measured original, so a scoped exact saved-word inverse is different. wdev_set_promis calls hal_sniffer_enable then misc/control packet helpers. For beacon-only trial, assess whether sniffer policy actually needed; do not broaden control capture or assert automatic ACK suppression based on RX filters alone. Prefer combined RX-only debug observation with unchanged policy first, then qualify sniffer forward/inverse if no frame. If additional independent TX isolation or hardware observation is needed before combined experiment, document the specific blocker; do not release RF force fields on inference.

## Concrete integration and gates

The D63 capture demonstrates that the existing joint guard already accepts the analog-active state: at 113.400970 and 113.715057 it checked clock 001be7ff, CTRL 0005b000, FE 4080ca50, PA 01017e00/00040000 and AGC gate/control c3c4bef5/32404ffe; the entire analog phase was ~1.54 s. No changes to the common live/joint guards are needed. Do not reuse the inactive-FE-only clock guard for the active combined trial.

Add a new default-off D65 property after D64, +4000 ms combined MAC/dwell budget (56150 ms), separate sub-deadline min(combined, now+4000ms), retain D63/D64 sub-deadlines and all existing baseline stores/checkpoints unchanged. After the completed D64 inverse, independently verify D62.1 formats and fixed pristine descriptors, compare all D64 words to original pair values, then enter existing guarded RX PBUS/clock/AGC sequence. Verify exact active FE and PA words, the complete rc guard, both formats, D64 pairs, DMA base encoding and CTRL 0005b000 before publishing CTRL 8005b000. For the active D65 guard use s31_worker_rc_check, s31_worker_mac_on_rx_live, exact analog FE/PA words and stable formats; do not use s31_worker_mac_clock_live in this state because it explicitly excludes the analog-active context. Revalidate before any MMIO, preserve FE force-off and TX clocks and PA masks. Keep a bounded 200 ms receive window and no association, probe or TX actions. Treat allowed cursor/event words as observations, not memory pointers or inferred interrupt state. If the full active checkpoint is safe, disable CTRL to 0005b000 with the exact guard; do not require descriptors pristine after enable. Read two fixed-offset snapshots of all 48 descriptor bytes; verify stable, identical buffer and next addresses against the original finite list. Bound all buffer accesses by the original CPU allocation and fixed offsets, not any DMA data. Descriptor ctrl changes and nonzero data are evidence only, not decoded frames. At minimum preserve metadata, fixed-buffer byte counts and deterministic bounded bytes; no payload interpretation without ABI evidence. Then inverse known AGC/PBUS/FE sequence. Keep allocation/claims pinned through external reset on all post-edge outcomes. On fault no retry or speculative inverse. D65 summary must separately distinguish a successful guarded window with zero writebacks from actual writebacks; even writebacks alone cannot establish a beacon.

Extend extracted model to cover unchanged D59/63/64 flows, D65 without D64 refusal, exact two additional CTRL stores versus baseline, all active guard failure points, lost grant or deadline before forward/after forward/before inverse, finite DMA writeback (including a changed owner/length with valid fixed addresses), invalid pointers (never follow), mismatched snapshots, no-frame case, and pinning on every post-edge path. Preserve old profile logs/contracts. The D65 physical parser must require closed analog inverse, explicit bounded window and exact store order, including all earlier D64 markers. Physical Wi-Fi functionality remains unproven until an independently validated actual on-channel beacon.

## D64 measured inputs for D65

The silicon D64 before/active/after words were identical:
201040d8=201040dc=201040e0=0001e7c0; 20104104=87800000;
20104114=000000ff; 20104118=00e00000; 20104c80=f8010c80;
20104c8c=a3c81d2c; 20104c98=00000010; 20104cbc=00000000;
20104e04=00000000. Preserve them in the D65 active guard via the
earlier D64 sampled values; their stability does not establish that
all ACK, trigger, or TX paths are inhibited. Do not copy production
initialization writes into these words. W510 associated channel 7,
2442 MHz, 20 MHz bandwidth, RSSI -32 dBm, beacon interval 100 TU;
this establishes an independent nearby beacon source, not a received
frame at the ESP32-S31 or a measurement of its TX emissions.

## Implemented diagnostic contract

This profile is an experimental diagnostic. The physical result follows below.
Apply wifi-runtime-worker-mac-rx-window.dtso after the D64 overlay.
The prior D64 result remains unchanged. The D65 working implementation
uses the existing exact joint RC guard for all analog commands, and
re-reads D64 inventory and both format words at entry, each active
boundary and closing inverse. The measured gate value c3c4bef5 and the
synthetic e3c4bef5 both map to c3c4bef5 when bit 29 is cleared; the exact
saved value is restored. The AGC control remains 32404ffe outside the
two verified pulse writes. It adds no new analog command values, RF
force release, TX writes, or queue policy changes.

After a complete D64 inverse, D65 enters the known analog context,
verifies the pristine finite list, enables bit31 and holds a bounded
200 ms sleep. Both CTRL writes are logged write-ahead; an uncertainty
in a guard prevents further speculative writes. After exact disable,
it collects two matching fixed CPU-offset snapshots of the 48-byte
descriptor table and the first 128 bytes of each 2216-byte buffer.
The four fixed addresses and buffer capacities must be unchanged and
candidate length must not exceed the buffer. No hardware pointers are
dereferenced. The prefix comparison does not examine the entirety of
every buffer and cannot establish absence of data beyond 128 bytes.
It reports raw changed descriptors and prefixes, or no-frame-evidence
(only no change within the measured data). Only then does it restore
the AGC, PBUS and RX clock using the qualified inverse steps.

Captured words and prefixes are raw evidence. The D65 window is not a
claim of RF silence or lock, DMA idle, received beacon, or association.
DMA and MMIO claims are pinned through mandatory reset. The host
verifier independently enforces fixed geometry, snapshot equality,
two exact write-ahead markers, bounded window and analog restoration.
It also rejects malformed or reordered records.

The offline ABI audit corroborates candidate offsets in two SDK
revisions, but neither establishes FCS policy nor proves RF reception.
In the D62.1 format with bit 23 of 20104098 clear, get_sublen_offset
returns 56 or 56 plus a variable aligned sublength from bytes 42/43;
wDev_ProcessRxSucData adds 8 to that result before consulting the
candidate MPDU. This is not a verified physical packet format.

## W510 silicon qualification — 2026-12-05

Kernel commit 98fac706a7d354075e221724d1825238de208451.
Build on Linvora-dev with the existing RV32 toolchain/configuration;
no kernel compiler warnings/errors, checkpatch strict 0 errors,
0 warnings and 0 checks. The MAC clock trial frame is 1280 bytes
(limit 1280) and the separate D65 routine is 144 bytes.
The overlay changes only esp,phy-mac-on-rx-window-trial.
Existing DTB decompile warnings were unchanged.

The exact extracted model passed 26 D65 cases, including no-frame,
synthetic valid writeback, already-enabled AGC as observed on hardware,
D64 fault, format/guard/descriptor faults, loss of grant/deadline,
FE/TX/PA drift, unstable cursor/descriptor/data, malformed pointer,
size/length, and dropped inverse. Coverage is asserted.
All 56 groups passed in optimized and ASan/UBSan runs (112 model
markers, exit 0); prior D64, D63 and D62.1 cases retained.
The independent host parser passed synthetic valid and negative
cases, including wrong length/pointer, mismatched snapshots,
wrong summary, incorrect timing and reordered stores.

At boot time 105.877162 the raw next/last/event values were 00000000.
Active analog context fe=4080ca50, pa=01017e00/00040000,
clk1=001be7ff; the two write-ahead CTRL records were at
105.909216 and 106.150697. Post-disable next/last/event still zero.
The four fixed descriptor controls remained 822a08a8 (owner=1,
initial size/length=2216), both descriptor snapshots agree,
and all observed buffer prefixes were zero before and after.

```text
S31_MAC_RX_WINDOW outcome=observed stage=complete evidence=no-frame-evidence changed_ctrl=0 changed_buffers=0 hold_us=200000 elapsed_us=241710 disabled_verified=1 analog_restored=1 pinned=1
S31_MAC_RX_WINDOW_PHYSICAL_PASS
```

This is a successful guarded **diagnostic**, not a working receive
path. No observed descriptor writeback, no nonzero bytes in the
measured 512-byte prefix total, no frame or beacon proven. Data beyond
those prefixes was not sampled. The separate W510 associated link
at 2442 MHz reported -33 dBm and beacon interval 100 TU, which is not
an ESP32-S31 RF measurement.

All prior host physical pass markers were observed. Candidate full
16 MiB digest matched before boot. Rollback full 16 MiB digest matched;
original Linux booted with CPUs 0-1 and eth0, UART free,
FINAL_STATUS=0. USB external storage not attached/tested.
The W510 management interface remained on the original channel.

SHA256:
- xipImage: b8c6f764c1fb7ca70436b65aa1e2a760080a8b10d2f2461fcf14cdac233d5586
- bench.dtb: 96d8158b1654d3060594afa4eececbc1ff0574761b47faf1e97f5d066d297793
- candidate full: a5a3429cb6d82be1259b578082dc50a1334351fd9b08da50d7f342bf1a7989c3
- original full: 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
- W510 evidence tar.gz: 153b3afee1999d327e28fcc0761d565a7d8fc0305b0eabc01fa018f923586de5

Private Linvora-dev: wifi-first-20261127/runtime-worker-rx-window-65.
W510: qualification-20261204/d65.

Next investigate independent RX force-off dependency. The v6.1.1 PHY
implementation supports the TX field [11:10] and RX field [9:8]
distinction; the D65 boot earlier read back 00800850. A scoped
analog-active 4080c850 candidate would preserve TX force-off,
TX clocks and PA/PBUS masks, but is not yet a qualified receive
configuration. Current SDK ROM implementation and independent
RF/TX silence remain unverified. W510 only has one management
radio and wired Ethernet has no carrier; no second RF monitor
attached. No speculative RF force release or TX enable performed.
