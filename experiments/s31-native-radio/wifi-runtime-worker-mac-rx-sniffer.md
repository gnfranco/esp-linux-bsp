# D67 scoped MAC sniffer policy diagnostic

D67 starts from physically qualified D66 kernel
`5e570097ce7e2982a2630a4e6faf7c567fe2f175` and BSP
`24c6e4324bdfedb11305fd7f8f45843adc62be63`. D66 verified RX-only FE release
and inverse with no frame evidence. The concurrent W510 monitor recorded
2947 reference AP beacons on channel 7.

Apply `wifi-runtime-worker-mac-rx-sniffer.dtso` over the complete D66
profile. The overlay adds only the default-off
`esp,phy-mac-on-rx-sniffer-trial` property. Profile validation requires
D66 and its inherited prerequisites.

## Register scope

The cached D64 `s31-radio` and `s31-radio-v6.1.1`
`hal_sniffer_enable` disassemblies share SHA-256
`47fb92e6a4469c77123020069b16ddf546ff7cac59ad535919e7ef715f2d88ca`.
At `201040e4` they set bit 17, clear bits 0 through 3 individually,
clear bit 8, then clear bits 7 and 9 together. Bits 0 through 3 are
already zero in the qualified baseline. D67 issues the six changed-word
stores below. Its inverse restores the saved baseline, keeping bits 0
through 3 clear. The SDK disable routine sets those bits.

| Attempt | From | To |
| --- | --- | --- |
| 1 | `0001e7c0` | `0003e7c0` |
| 2 | `0003e7c0` | `0003e6c0` |
| 3 | `0003e6c0` | `0003e440` |
| 4 | `0003e440` | `0003e6c0` |
| 5 | `0003e6c0` | `0003e7c0` |
| 6 | `0003e7c0` | `0001e7c0` |

D67 exercises the isolated HAL policy subset. The cached
`wdev_set_promis` wrappers also update SDK software state and call
miscellaneous- and control-packet filter helpers. D67 confines its
added writes to the single policy word and leaves the D64 TX inventory,
DAC-off state, PA masks and TX/FE isolation under their existing guards.
There are no new PHY or RFPLL changes, TX operations, probes, or
association attempts. The diagnostic provides no independent evidence
of TX quiet or RF lock.

## Ordering and failure behavior

The D65 analog-active guard, disabled MAC RX, forced-off RX FE and pristine
fixed descriptors qualify each install edge. Each store has paired
readback, followed by the full guard using a proposed expected word.
Only a successful pair and guard advance the joint expectation. The
window runs under the existing 4 s sub-deadline with the same 200 ms
requested hold and 56150 ms combined dwell.

1. D64 inventory completes and D65 logs its pre-window raw and active records.
2. Policy attempts 1 through 3 each log `S31_MAC_RX_SNIFFER_STORE` and
   `S31_MAC_RX_SNIFFER_VERIFIED` with address and exact words.
3. D66 releases RX FE. D65 enables MAC RX, holds, and verifies MAC disable.
4. D66 verifies the RX FE inverse. Policy attempts 4 through 6 restore
   the saved word before the post-window snapshots and AGC/PBUS/clock inverse.
5. The window summary records bounded descriptor/prefix evidence and the
   terminal MAC-clock record requires reset.

STORE records are write-ahead. Failed edges stop the sequence with
`stage=sniffer-install` or `stage=sniffer-restore` and pin DMA and MMIO
claims through reset. The host validator accepts D67 via
`validate_d65.validate(log, base, sniffer=True)`. A raw candidate is a
bounded writeback or sampled-prefix change. This diagnostic subsequently received
physical qualification below.

## Physical qualification -- 2026-12-06

Kernel 3d2ef946c0510ae9bc0b3e5e5be50aa7abc33f5d. Extracted model (optimized and ASan/UBSan), including 28 D67
cases, passed; RV32 XIP build clean and strict checkpatch zero findings.
XIP SHA256 0c148508c5836d39c11ff5a144cbbeac39425d5b48f78b904b56984cae2c627c.
All six policy edges and exact rollback verified. The 200000 us requested
window elapsed 260892 us; all four descriptor controls and sampled 128-byte
prefixes unchanged, next/last/event zero, no-frame-evidence.
Disabled, analog-restored and pinned flags all 1. Physical PASS qualifies
the guarded transitions, not RF lock or reception.

W510 independent monitor recorded 3111 channel-7 (2442 MHz) reference
beacons, zero kernel drops. Managed connection preserved; reference traffic
does not establish S31 TX quiet or lock. No native frame proven.
Original 16 MiB flash digest verified after rollback, boot restored, UART
free, FINAL_STATUS=0. No external USB storage validation.

Original SHA256 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.
Candidate full SHA256 f088f6ae975b43a3c615da6c40bccb0d83c60921a39a35ca547cb1b8dffaa4a8.
Evidence archive SHA256 d1e69e72191a4bb660460f695c14765f6487b1073c4d0b939a76bfbf4afc88f2,
all 18 manifest files verified on Linvora-dev under runtime-worker-mac-sniffer-67/evidence.
Package SHA256 784e1e233c8342811b9e1985cb8b47909c5bc2382a17a25d8234edaaa6b8a6d6.

Next: D68 read-only clock, power and ANA controller state snapshots. CP DONE
means calibration completion, not RFPLL lock. Compare against a separately
qualified IDF reference if no independent lock indicator exists.
