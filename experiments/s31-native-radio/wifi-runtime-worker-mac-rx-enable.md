# D63 MAC RX enable and inverse

Apply `wifi-runtime-worker-mac-rx-enable.dtso` after the D62.1 format
overlay. The default-off `esp,phy-mac-on-rx-enable-trial` property requires
D62.1 and all of its prerequisite profiles. D63 adds 2000 ms to the MAC
phase and raises the worker dwell to 51150 ms. D62.1 and D63 each have a
separate deadline capped at 2000 ms from entry and at the combined MAC
deadline.

The matching cached vendor `hal_mac_rx_enable` and `hal_mac_rx_disable`
sections set and clear bit 31 at `20104080`. D63 requires D62.1's verified
format preparation, four verified reload stores, a cleared command, the
prior exact base encoding and fresh fixed CPU descriptors. The joint
guards retain FE `00800a50` with both force-off fields, the qualified
MAC clock word with TX PA/PBUS clocks off, and the original ownership,
reset, IRQ, queue and format checks.

D63 reads CTRL, next, last and event twice each, in that order, at the
`before`, `active` and `after` checkpoints. CTRL must exactly match
`0005b000`, `8005b000` and `0005b000` respectively. The other pairs must
be stable and different from all ones within each checkpoint. The driver
treats those values as raw observations and uses fixed CPU descriptor
offsets. Each checkpoint includes two fixed CPU descriptor comparisons
and full guards. The first store has a DMA write barrier. The second
store requires the complete active checkpoint.

Successful and failed attempts both require external reset. An uncertain
checkpoint ends the trial without retry or speculative inverse. After any
attempted MAC clock edge the fixed DMA list and resource claims stay pinned.
D63 makes no RF, TX, PA or clock writes. These observations establish no
RF quiet, automatic response suppression, DMA idle, valid cursor address,
or frame delivery.

## Log grammar

```text
S31_MAC_RX_ENABLE_WORD stage=<before|active|after> addr=<hex8> pair=<hex8>/<hex8>
S31_MAC_RX_ENABLE_STORE attempt=<1|2> addr=20104080 value=<8005b000|0005b000>
S31_MAC_RX_ENABLE outcome=<observed|failed> stage=<d62.1|preflight|before|active|after|complete> attempted=<0..2> verified=<0..2> checkpoints=<0..3> disabled_verified=<0|1> pinned=<0|1>
```

Fields in angle brackets denote alternatives or ranges. `hex8` is eight
lowercase hexadecimal digits. The word addresses in each checkpoint are
`20104080`, `20104088`, `2010408c` and `20104c48`. Store records are
write-ahead, and the counters advance before issuing stores. A fault can
truncate a checkpoint. Only a fully guarded inverse sets
`disabled_verified=1`. A zero leaves the final condition unverified,
including when D63 refused before deliberately enabling RX. With D63
selected the D62.1 format and reload summaries report their historical
phase outcomes. The D63 summary and the MAC clock reset-required marker
report the terminal result.

## W510 silicon qualification — 2026-12-05

Kernel commit: 63bc92029c8e1a5111e6cda0ced143fe38cb1676.
Built on Linvora-dev with the existing RV32 toolchain/configuration;
no build warning/error, strict checkpatch 0 errors/warnings/checks,
MAC clock trial stack frame 1248 bytes (limit 1280). The overlay changes
only esp,phy-mac-on-rx-enable-trial relative to the qualified D62.1 DTB.

Matching cached vendor HAL enable/disable code sections are byte identical
in both SDK revisions. SHA256 respectively:
- eea8db7a1ad578912982a6f8fcb54c030ca59d39d13b356f235b1c0b68af1304
- 51d8ca8ecbcbb444ec0172944935e0878e426eb5e9d48c0b925b0490903748f6

Exact extracted model: 17 D63 scenarios (including split deadline,
dropped stores, reserved/CTRL drift, cursor all-ones/unstable, descriptor
drift in each checkpoint, grant/deadline loss, FE/queue/format change and
failed prerequisite), 32 unchanged D62/D62.1 cases, 54 groups in each of
the optimized and ASan/UBSan runs (108 PASS markers), exit 0.
An additional -O0 diagnostic run passed all 54 groups.

D62.1 repeated successfully: low byte of 2010407c cleared from 1000000c
to 10000000, 20104098=00280100, four reload stores verified, command
self-cleared in one poll, base 2f034000 (raw 00034000).

| Address | Before, paired | Active, paired | After, paired |
| --- | --- | --- | --- |
| 20104080 | 0005b000 | 8005b000 | 0005b000 |
| 20104088 | 00000000 | 00000000 | 00000000 |
| 2010408c | 00000000 | 00000000 | 00000000 |
| 20104c48 | 00000000 | 00000000 | 00000000 |

Two write-ahead records at boot timestamps 114.703805 and 114.767107
(~63 ms apart); the reads and guards completed in the expected order.
The kernel reports:

```text
S31_MAC_RX_ENABLE outcome=observed stage=complete attempted=2 verified=2 checkpoints=3 disabled_verified=1 pinned=1
```

Independent host parser: S31_MAC_RX_ENABLE_PHYSICAL_PASS and every prior
physical marker. Candidate full 16 MiB digest matched before boot.
Original 16 MiB digest matched after restore, Linux original started with
both CPUs (0-1), eth0 present, UART free, FINAL_STATUS=0. USB external
storage not attached/tested. W510 managed channel 7 (2442 MHz) unchanged.

SHA256:
- xipImage: ac27c2b20536eb975aa8058e004f4e3cd66dd31f79bcfe6768908e22963eb454
- bench.dtb: e9d7e047e7d8c7120b85046a29b4c6493d6248648c12e41214de3a0a7c7ff6f4
- candidate full: e2e231ba07172e0d6b3f5da49e9bb238ed5b3e9e1b42cba0c7f0aaab09e40a7e
- original full: 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
- W510 evidence tar.gz: 2f3e497a9fc7ce1c0ffedbea6f151325ecb626b0117694d267dfc2d2af740975

Private Linvora-dev: wifi-first-20261127/runtime-worker-mac-rx-state-63.
W510: qualification-20261204/d63.

This proves only the bit31 transition/readback and guarded inverse under
the analog force-off context. No frame reception, RF lock, RF quiet,
DMA idle, automatic response suppression or Wi-Fi association proven.
Next qualify remaining TX/response inventory and independent TX isolation
before considering RX-only RF release; no speculative register writes.
