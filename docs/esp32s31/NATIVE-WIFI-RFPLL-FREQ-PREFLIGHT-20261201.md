# ESP32-S31 offline RFPLL first-frequency preflight

**Unqualified model.** The experiment models the direct SDM transaction for
one fixed passive 2.4 GHz channel. It performs no MMIO or hardware writes and
provides no evidence of PLL lock, RF enable, or RX readiness.

The factual sequence comes from the handoff and observations supplied for
the pinned Orion ROM (SHA-256
`a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87`)
and vendor ELF (SHA-256
`04a732c4c26947bc38fd5ba48e9d0383f439350add6a3e7c320847cac5bbc496`).
[Orion handoff](NATIVE-WIFI-HANDOFF-20261201.md)

## Vendor initialization and channel selection

The observed `phy_i2c_init1` write order is below. Register numbers are
decimal and literal values are hexadecimal.

| Slave / master | Writes in order |
| --- | --- |
| `0x6b` / 1 | `1=01, 2=73, 3=ba, 4=88, 14=f4, 9=02, 7=fd, 8=bb, 5=01, 6=11, 12=a7, 13=7a, 10=08, 11=04, 15=81` |
| `0x62` / 1 | `0=68, 4=a8, 15=saved byte, 11=44, 21=08` |
| `0x63` / 1 | `6=00` |
| `0x62` / 1 | `13=0a` |
| `0x67` / 1 | `2=27` |
| `0x66` / 0 | `2=70` |
| `0x67` / 1 | `24=params[3]+2, 25=params[3]+2` |

After charge-pump calibration, `phy_rf_init` calls command RAM init, reads
SAR2 slave `0x69` master 0 reg 4 bits 3:0, calls SAR2 init with 1400 if
those bits are zero, then calls XTAL duty init with 0, FE update, and
frequency hardware init. Command RAM indices use base `0x2010fc00` and
stride 4. The observed encoding is `slave | (reg << 8) | (value << 16)`.
Other field semantics and required entries remain open. Any future command
RAM programming needs verified entries. The TXRF group is evidence only,
with no blind replay or TX enable. Init dependencies, shared resources,
and readbacks remain pending.

Normal 2.4 GHz selection uses the hardware sequencer. The low byte at
`FE+0x1c` takes frequency in MHz minus 2400, followed by a bit 19 pulse.
The vendor polls `FE+0x28` bit 8 without a bound. That bit reports sequencer
completion. The vendor also uses a separate direct path for frequency-table
preparation. Its sufficiency for RX remains unverified.

## Direct transaction model

For channels 1–13 with 40 MHz XTAL and zero frequency correction, use
`f = 2407 + 5*ch` MHz and `word = f*2**21//120 - 2**24`. Example words
for channels 1, 6, 11 and 13 are `0x1833333`, `0x189dddd`, `0x1908888`
and `0x1933333`. The native XTAL check exists and the reference sdkconfig
specifies 40 MHz. Runtime frequency correction remains undetermined.

Audit master 1 routing for SDM slave `0x63` (selector bit 4, route bit 6
clear) and RFPLL slave `0x62` (selector bit 5, route bit 7 clear).
On RFPLL, clear reg 11 bit 6, set reg 2 bit 7, then set reg 2 bits 5:0
to 63. On SDM, clear reg 0 bit 3, write word bits 26:19, 18:11 and 10:3
to regs 3, 4 and 5, and put bits 2:0 in reg 6 bits 2:0 with the other
bits preserved. Set SDM reg 0 bit 3. Restart RFPLL by clearing reg 0
bit 6, clearing then setting bit 5, and setting bit 6.

RFPLL reg 7 bit 1 reports calibration done. The vendor checks it up to
100 times with 20 µs delay. The model records a pre-restart baseline and
post-restart samples without sleeping. A low baseline can arm the first
high sample. A high or missing baseline requires a sampled low followed
by a high. Without that transition the model reports a freshness timeout, separately
from an observed high DONE bit. A missing baseline or missing sample is
marked as a read fault and cannot satisfy the native freshness gate. A
future native command failure must abort rather than skip the sample. Completion
of this calibration leaves PLL lock unverified. Capacitor status is in
reg 12. The capacitor code comes from reg 5 with reg 7 bit 2 as its high
bit and is written via reg 1 and reg 2 bit 6. The capacitor algorithm
remains pending.

From the BSP root, run
`python3 experiments/s31-native-radio/test-rfpll-frequency-plan.py`.
Next, compare a vendor direct fixed-channel trace against the route,
ordered writes, and calibration samples before attempting a guarded
native stage.

## Independent review and bench availability

The previous native owner log explicitly reports XTAL 40 MHz and tick 39.
The pinned reference invokes frequency table preparation with zero correction;
this does not establish an independently measured oscillator error. The
reference table uses direct calibration at anchor frequencies and builds
per-frequency SDM/cap/XTAL duty entries. Direct programming therefore remains
a diagnostic shortcut candidate, not an RX substitute proven on silicon.

No new RF state or flash changes were made. Orion serial was free; its
existing Wi-Fi cache (no new scan requested) showed only channel 36 at
5180 MHz. A known 2.4 GHz beacon source still needs to be established
before actual passive capture. Do not select a channel from this cache
for the 2.4 GHz experiment.

Eight host test groups passed, including all 13 channel words, round-trip
encoding, ordering, unsupported inputs, mask preservation for all 256 byte
values per operation, and bounded status observations. The existing route
audit also passed 14 selectors and rejected eight master mutations. This
is an offline checkpoint, not a Linux physical checkpoint.
