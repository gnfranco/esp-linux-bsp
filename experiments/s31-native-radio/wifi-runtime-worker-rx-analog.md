# ESP32-S31 native RX analog trial

Append `wifi-runtime-worker-rx-analog.dtso` to the physically qualified
[RX active stack](wifi-runtime-worker-rx-active.md). The starting kernel
is `4d07002c754cc5c6cb3bac8da9a2001c44e34546` and the BSP is
`1ed84c93bfcf501069c5ed2e9d0f52c59d9d2fef`. The overlay opts in via
`esp,phy-rx-analog-trial` and requires the RX active profile. It adds
only the property and keeps the 18 existing MMIO resources. Use this
variant for the first-beacon effort with noise floor calibration skipped.

For an explicit noise setup trial, use
`wifi-runtime-worker-rx-noise.dtso` on the same RX active stack. It enables
both `esp,phy-rx-analog-trial` and `esp,phy-rx-noise-trial` and appends
four-byte MMIO claims at `0x20107c44` and `0x20107c50` for 20 resources
total. The driver requires the analog opt-in when the noise property is
present.

After the prior bootstrap, the worker takes a raw baseline, clears
FE+0x88c bit 26 and sets FE+0x884 bit 0 to enter PBUS debug mode.
It then enables the RX-only clock. The exact FE+0x890 status progresses
from `00800a50` to `40800a50` to `4080ca50`. The intermediate
mode transition admits either full work or debug status. The frequency
sequencer stays disabled, MAC stays disabled, TX clock bits 17:16 stay
zero, and the shared TX/RX force-off controls stay asserted.

| Order | PBUS device/register | Value | FE readback | Field shift |
| --- | --- | --- | --- | --- |
| 1 | 4/1 | 0 | 0x8a0 | 0 |
| 2 | 4/2 | 1 | 0x8a4 | 18 |
| 3 | 5/1 | 0 | 0x8a4 | 9 |
| 4 | 0/1 | 64 | 0x8a0 | 18 |
| 5 | 0/2 | 0xbf | 0x8a0 | 9 |
| 6 | 1/1 | 393 | 0x894 | 9 |
| 7 | 1/2 | 0 | 0x894 | 0 |

The fixed sequence follows the audited ECO0 RX-on and readback
semantics. The 4/1 and 0/1 fields are independent. The PA/TX fields
4/1 and 5/1 stay zero. The 0xbf value is the uncalibrated static default.
The driver derives exact full readbacks from the tuples and checks all
five words after each bounded busy poll and again after clearing the
trigger. The active words at FE+0x894 through FE+0x8a4 are `00131200`,
`00000000`, `00000000`, `01017e00`, and `00040000`. PWDET bit 20
stays set throughout this phase.

Both variants use the existing AGC gate and activation pulse. Two
active samples are separated by a requested 100–101 ms sleep.
`S31_RX_RAW` reports the directly read AGC words at offsets 0x50 and
0x6c and the derived raw noise and RSSI integers. These values do not
establish calibrated dBm, RF silence, LO lock, or frame reception.

With noise enabled, the worker sets bits 23 and 28 at `0x20107018` in
order, then sets bit 0 at each of the two new resources. It checks full
words before and after each store and during both observations.
`S31_RX_NOISE_FAILURE` reports the stage, check, zero-based step index,
fixed physical address, old word, expected word, and both readbacks.
A failed guard before the store reports the readbacks as `unread`.
The analog-only variant leaves all three noise registers untouched.

The inverse restores the saved AGC controls and, when enabled, the noise
controls. It then clears the vendor RX-off tuples 0/1, 1/1, and 1/2,
followed by 0/2 and 4/2. With the RX clock off, the worker clears
FE+0x884 bit 0, sets FE+0x88c bit 26, and restores the latch to
`5ffa0000`. The final five words retain
PWDET bit 20 with every override cleared. The opt-in reserves 1.75 s
for the phase and its inverse, within a 31.15 s profile dwell.

Success reports `S31_RX_ANALOG_RESET_REQUIRED outcome=restored
stage=final commands_verified=12` with the final latch, mode, and
status and `noise=skipped` or `noise=verified`. Uncertain state stops
further stores and pins the resource claims. The terminal owner
requires external reset on either outcome.

## Physical evidence from runtime-worker-rx-analog-44

The first attempt stopped on a transient TSENS refusal. The retry
verified all seven RX-on PBUS commands with TX clocks disabled and
FE+0x890 at `4080ca50`. It stopped at `noise-setup` before AGC activation.
The prior marker did not identify the failing register. The retry did
not produce active raw samples, verify the inverse, or establish beacon
reception. The original full flash was restored and the bench released.
The analog-only variant subsequently passed; see the evidence below.

Run the exact worker model from the BSP root. It exercises the full
sequence, the active and restored words, the raw samples, stuck busy,
unrelated readback drift, a dropped inverse trigger, a late wake, and
a dropped noise write with both readbacks checked in the failure log.
The analog-only case verifies zero accesses to the noise registers and
a successful inverse.

```sh
ASAN_OPTIONS=detect_leaks=0 python3 experiments/s31-native-radio/test-wifi-worker-bb-clear.py /path/to/linux-s31
```

## Physical evidence from runtime-worker-rx-skip-noise-45

Orion: `~/source/build/s31-runtime-worker-rx-skip-noise-20261202`.
Candidate kernel SHA256 `1e4b9b6b85881ca078619f2b033b147822ea968c8033c5cdaeb8cc4a6f683116` (4306636 bytes);
DTB `d5e2cd95f10f49b3c7bdee933448f479bd9ab6dcab60a1438d2dd1ee300645e1` (13311 bytes);
full candidate `357a2cdf5b8cd10d8629eed8377c14ff45de4c8e55370a42e6aae4ef97329e22`.
18 resource claims. Seven model scenarios passed optimized and ASan/UBSan.
Strict checkpatch: zero errors, warnings, checks.

Physical result:

```text
S31_RX_RAW phase=before agc50=00010708 agc6c=fe000000 noise=-248 rssi=-62
S31_RX_RAW phase=active-first agc50=00010708 agc6c=fe000000 noise=-248 rssi=-62
S31_RX_RAW phase=active-second agc50=00010708 agc6c=fe000000 noise=-248 rssi=-62
S31_RX_ANALOG_RESET_REQUIRED outcome=restored stage=final commands_verified=12 pbus_latch=5ffa0000 pbus_mode=3ff87fff pbus_status=00800a50 noise=skipped
S31_RX_ACTIVE_RESET_REQUIRED generation=1 outcome=restored stage=final clock_verified=2 agc_verified=2 pulse_edges=2 samples=2 agc_gate=c3c4bef5/c3c4bef5 agc_ctrl=32404ffe
S31_RX_ANALOG_PHYSICAL_PASS
RESTORE_FULL_16MIB_DIGEST_PASS
RESTORED_RUNTIME_PASS
UART_FREE
FINAL_STATUS=0
```

All prior physical markers passed. Full original flash SHA256
`552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`
restored. No kernel log error matches. Raw samples identical before and
during RX: no evidence of received RF, fresh LO lock, or decoded frames.
This is a successful guarded analog control sequence, not qualified Wi-Fi.
The noise-enabled variant has not been validated on silicon with the new
diagnostics. MAC RX and DMA remain disabled.

Evidence SHA256:

- session.log: `40f03c584e51cc3f26cfa82e75bc222ca1fc87a52aaf1eee8302a2aa69280aad`
- owner.log: `3389b7b900833b30f2d4be72e27364478c9b0ccd1c46599c336f7ab1a3f1e1f6`
- terminal-dmesg.log: `68634b4fe6be2374146105364e40391252d99b2b0d0165b4d2ddb46032e990ba`
- candidate.uart: `6f1c184717dcb0d10e8699d8bdd5ba438c3cb512ef171967e508d70c097d3676`
- restored.log: `ea506ff95e5dbe8f0cbdebdc6a455877bbbc1bcae5514730fd373108dde54126`
- restore-verify.log: `393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c`

