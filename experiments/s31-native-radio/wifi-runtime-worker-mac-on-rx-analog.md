# D59 S31 MAC-on RX-only analog trial

Apply `wifi-runtime-worker-mac-on-rx-analog.dtso` after the complete
[D58 profile](wifi-runtime-worker-mac-on-base.md), with RX analog enabled
and RX noise disabled. The new property defaults off. It adds 4000 ms
to the lease dwell, for 47150 ms total. The MAC clock trial has an 11000 ms
deadline. The joint phase uses the earlier of that deadline and 4000 ms
from its own entry.

D59 runs once after D58 verifies the restored base with MAC still on.
The scoped guard checks the live grant, lease, clocks, reset and BB state,
then double-reads the exact 30 restored D58 words. CLK_CONF1 remains
`001be7ff`, with DAC off. RX CTRL remains `0005b000`, BASE `00800000`,
c70 `2f000000`, and RX next, last, end and event remain zero. Queue and
response words retain their D58 values. The original RC guard still checks
the full FE and PBUS journal, including zero TX clock and PA/TX overrides.
Only the existing PBUS busy transition uses the narrower live poll guard.

The joint phase uses D47's RX-only PBUS and AGC sequence and verifies its
full inverse before MAC-off. It requires 12 commands, two FE clock edges,
two AGC gate stores, two pulse edges and two active raw samples. A guard
failure stops stores and keeps the DMA allocation and claims pinned for
external reset. The joint phase does not arm DMA or store TX or response
policy. The observations establish neither global ACK suppression nor
measured RF quiet.

- `S31_MAC_ON_RX_RAW` records before, active-first and active-second raw
  AGC words and derived integers.
- `S31_MAC_ON_RX_CHECK` records entry, active-first, active-second and final
  verified clock, RX control/base, FE, PA words, AGC gate/control and guard count.
- `S31_MAC_ON_RX` records the restored or failed outcome, stage and verified
  progress counts with `armed=0`.

## Independent build and model qualification

Starting D58 kernel fc83d6e5afcf and BSP e351b5e, Codex CLI reached the
300 s deadline after writing the implementation and model. The outer
review added the explicit 47150 ms runtime admission and corrected two
model assertions to distinguish intentional D59 quarantine from the
restored D47 endpoint. The exact-worker model passed 46 joint cases per
configuration, including grant loss after each of 35 FE/PBUS/AGC stores,
entry refusal, MAC CTRL/base/clock/queue and FE TX/PA/AGC drift, and
local/lease expiry. Both optimized and ASan/UBSan runs passed all 50
groups (100 PASS records). Strict checkpatch reported 0 errors, warnings
or checks. The RV32 XIP build was warning-free. The DTB differs from D58
only by the new opt-in.

- xipImage SHA256: 27acc362e21cccabe75f2210f973eaa01be34316cf2b2b0097cc8fdc1f68c049
- DTB SHA256: d67202c3de884a08734f4bd73c3b2c3c1d24f5c5a897c564ce76ca81dbfbaeac
- Full candidate SHA256: 109fb18f89e092c6dc8b498eff8129aa009661ce079882dc846b28a5f4432126

## First physical attempt and timing correction (D59.1)

D59 reached the exact entry guard on the physical board but failed at the
first PBUS RX-on command after one FE clock edge, with 11 completed guards,
zero commands and no DMA arming. The worker reported terminal fault/reset
required and retained its claims. The original 16 MiB flash was restored,
verified byte-for-byte, and rebooted with two harts and eth0; UART was free.
Initial physical evidence archive SHA256:
b97e1ce8173f488a32fb74c9e5e0d8f55e1e1d0d01aa1b672184322d7013aa41.

The full pre-trigger guard may consume the 10 ms PBUS-local deadline when
that deadline starts before the guard. D59.1 starts the existing 10 ms
window after the guard, without changing the enclosing deadlines or the
store sequence. The exact-worker model injects 12 ms of guard latency
before the first command and verifies completion. A single failure marker,
S31_MAC_ON_RX_PBUS_FAIL, captures the command, fault stage, elapsed time
and last safe latch/mode/status values without additional MMIO on failure.
This is a timing hypothesis, not a confirmed physical root cause.

All 50 model groups passed in both optimized and sanitizer configurations
(46 joint cases per configuration), strict checkpatch was clean, and the
RV32 build had no warnings. The opt-in DTB is identical to D59.

- D59.1 xipImage SHA256: 7f787c5ceab6e7cc2286ea73e359be2c3c1e119062052a706bb5a400c79817e5
- D59.1 full candidate SHA256: eef17618d19f5ac359fc709050e7b097314d092ec2f945c5f2c90d1c93d22956

## W510 D59.1 physical qualification (2026-12-05)

Kernel 397929019182. The full baseline and candidate flash digests
matched. The host validator returned S31_MAC_ON_RX_PHYSICAL_PASS and
all earlier physical PASS markers. The new phase completed in about
1.05 s with these observed checkpoints:

| Stage | Clock | RX CTRL | BASE | FE | PA words | Guards |
| --- | --- | --- | --- | --- | --- | --- |
| entry | 001be7ff | 0005b000 | 00800000 | 00800a50 | 00000000/00000000 | 2 |
| active-first | 001be7ff | 0005b000 | 00800000 | 4080ca50 | 01017e00/00040000 | 40 |
| active-second | 001be7ff | 0005b000 | 00800000 | 4080ca50 | 01017e00/00040000 | 43 |
| final | 001be7ff | 0005b000 | 00800000 | 00800a50 | 00000000/00000000 | 69 |

The AGC gate and control were c3c4bef5 and 32404ffe at all four
checkpoints. The raw sample words were unchanged (00010708 and
fe000000) and must not be interpreted as a received frame or calibrated
noise/RSSI. No PBUS failure marker was emitted.

    S31_MAC_ON_RX outcome=restored stage=final commands=12 clocks=2 gates=2 pulses=2 samples=2 guard_checks=69 armed=0
    S31_MAC_CLOCK_RESET_REQUIRED generation=1 outcome=observed attempted=3 verified=3 restored=0 cac_changed=1
    S31_MASTER_TERMINAL_RESET_REQUIRED generation=1 stores=2 ana18=2900e448

This confirms the corrected guarded RX sequence on the same board,
not definitive isolation of the initial D59 failure cause. Frequency
programming at 2437 MHz was done-observed with low_to_high=0, not an
independent RF lock measurement. No DMA activation, reception, ACK
inhibition, RF-quiet measurement or association is established.

Original flash rollback: verified 16 MiB SHA256
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.
Restored boot passed with both harts and eth0; UART free; FINAL_STATUS=0.
Private D59.1 evidence archive SHA256:
a3354816dc2ab6213ebf0639c19b620ff418af33976399ca26b3d4e43a8fb0a9.
All 14 evidence files verified independently after transfer, under
runtime-worker-mac-rx-analog-59-1/w510-evidence.

Next gate: default-off fixed channel 7 test (2442 MHz, SDM 018b3333),
then independent TX/automatic-response inhibition and finite pinned RX
DMA activation and shutdown qualification. No public PR yet.
