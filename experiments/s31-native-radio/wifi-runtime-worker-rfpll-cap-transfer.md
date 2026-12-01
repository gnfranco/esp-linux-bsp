# ESP32-S31 native RFPLL capacitor code transfer trial

Append `wifi-runtime-worker-rfpll-cap-transfer.dtso` to the fixed-channel
RFPLL frequency stack. The default-off `esp,phy-rfpll-cap-transfer-trial`
property requires `esp,phy-rfpll-freq-trial` and its prerequisite chain.
The worker uses the existing terminal reset path.

The pinned vendor audit in the [frequency preflight](../../docs/esp32s31/NATIVE-WIFI-RFPLL-FREQ-PREFLIGHT-20261201.md)
identifies a nine-bit capacitor result on master 1 slave `0x62`.
After the channel 6 restart, bounded DONE observation, independent SDM
readback and capacitor snapshot, copy all of reg 5 to reg 1 and copy
reg 7 bit 2 to reg 2 bit 6. Preserve every other bit of reg 2. Reg 12
is logged as telemetry. With the previous bench snapshot `0b/07/02`,
the derived code would be `0x10b`. The implementation derives it on
each run.

The transfer reuses the active RFPLL selector and route inside the existing
frequency phase, including its 8 s budget, 500 ms selector restore window,
10 ms per-command deadline and the inherited RF power, clock, resource,
owner, lease, two-hart and TX/RX/frequency inhibit checks. Each destination
is read first. A changed value requires a fresh write echo and an
independent readback. A failing command or readback stops the transfer.
Any partial store is terminal and requires reset. After successful transfer
and selector restoration, `S31_RFPLL_CAP_TRANSFER_RESET_REQUIRED` reports
the derived code and whether a DONE edge was captured, in the same
generation as the frequency and master terminal markers.

The TSENS sample can report `baseline-only` for this profile when the
baseline and all eight guarded raw samples equal `0x80`. Downstream
stages do not consume a temperature value. Bus failures, control drift and
invalid raw samples such as `0xff` still refuse progression. The earlier
frequency profile retains its activity gate.

## Remaining work to a passive beacon

A high DONE sample can predate the restart. The sampled code may therefore
be stale, and destination readback gives no independent LO lock or
frequency evidence. The pulse and correction/tracking algorithm remain
outside this transfer. To resolve those dependencies, inspect
`phy_rfpll_cap_init_cal_new`, `phy_rfpll_cap_correct_new` and their
frequency-table caller in the pinned ECO0 ROM/vendor ELF. Capture ordered
reg 0/1/2 writes, reg 5/7/12 samples across the restart, and an independent
LO observation on the fixed channel.

For FE and sequencer bring-up, extract the index/word store trace and
consuming triggers from `phy_i2c_master_cmd_mem_init` and the hardware
frequency-init path. For FE, capture the masks and ordering from the
conditional SAR2 and FE-update path, especially FE offsets `0x40c`,
`0x420`, `0x438`, `0x808`, `0x80c` and `0x818`. Resolve field
semantics and separate shared LP AON dependencies before extending the
owned write set. Then identify the receive-only enable and MAC RX
buffer/descriptor path, prove TX remains inhibited, and try a real
2.4 GHz beacon source on the chosen channel. This profile leaves both
RF paths inhibited.

## Physical result — 2026-12-01

Kernel `6d40238b679efd77b62b81c2a4da7d091945abb3` on experimental branch.
49 frequency, 53 charge-pump, 106 TSENS model cases and prior
regressions passed optimized and ASan/UBSan; strict checkpatch and
incremental XIP build clean. Codex timed out after saving changes;
independent model and build completed. Overlay changes only the
opt-in property. XIP SHA256
`82110ba17e8422c2f5917438c8126d483f8c2d01ff9ac6c2cf3392ca31ff3fe5`,
DTB `760d7a2e6228d47418fa81602dc197f67cc07aa4bdfa8689910c4662faee531b`,
full candidate `727b47ef906cfae8bfc4e5691a7e7d94706876a8ad09b6641ac4243cf068028b`.

Orion `~/source/build/s31-runtime-worker-rfpll-cap-20261201`:
FINAL_STATUS=0, baseline and candidate full digest verified,
TSENS raw-active 7e/7f, RC and filters passed, charge pump code9
derived19 final73. Both restart transitions independently verified.
Channel 6 SDM 313bbb25; 56 commands, DONE observed, no fresh edge.
Reg5/7/12=0b/07/02; capacitor code 10b transferred and marker
S31_RFPLL_CAP_TRANSFER_PHYSICAL_PASS independently checked against
snapshot. No RX/TX, independent LO/lock or corrected capacitor
tracking demonstrated. The baseline-only TSENS alternative is
model-tested, not exercised in this successful physical run.
Original 16MiB digest, restored Linux and UART free verified.

Evidence SHA256:
- session.log: `3906944e149a6c5c1328387fda261ae3430bab923fa17b2bc9241a78148fbbb1`
- owner.log: `0184e963d3415371e84757fa9b315eee9cd4aecaa0e5e0ff352862f70caf79aa`
- terminal-dmesg.log: `b2c0a1da27723832908d08421e02088adf39abf9bac0a9f1af37257c28a4fa36`
- candidate.uart: `7809759bb3efc45200fd26743bcdd7487fef2237cefc26e0d1b320f7edeb3ddf`
- restored.log: `57588e850958f67b5aa1d1d39fe0d287e15d43968ec2c4203843c7ddfba31972`
- restore-verify.log: `393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c`

Next: implement minimum verified command RAM / FE update and RX
gain/AGC prerequisites; prioritize a passive beacon, keep TX inhibited.
