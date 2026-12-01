# Native TSENS measurement checkpoint

Linux base 30f7dbef9ff6c34c2482aef106262b3e620d6b25, BSP base
ab169c5cc2e68edd98ca10f9289c03b86638fa91. Apply
`wifi-runtime-worker-tsens-measure.dtso` last on the qualified DAC profile.
Its resource list appends the exclusive TSENS bank at 0x20818000 with size
0x2c, through SAMPLE_RATE. The trial uses the verified DAC latch for all
subsequent guard checks. The already-live 0xc0000000 analog rail stays powered.

## Continuous raw checkpoint

The official local ESP-IDF v6.2 S31
`temperature_sensor_ll_get_raw_value()` reads `TSENS.ctrl.out` directly.
This checkpoint reads the same raw field while powered. The meaning of
READY in this configuration remains unverified.

The terminal worker retains the exclusive 0x2c mapping and the guarded
LP clock/reset sequence. It enables documented CLK_CONF bit 0, checks
the reset snapshot, and requires CTRL sample enable and WAKEUP_CTRL
wakeup enable to be clear. Before powering the sensor it clears only
INT_ENA bit 0 if set. The CTRL power write masks LP wake and clears
CTRL interrupt enable. WAKEUP_CTRL and SAMPLE_RATE are read-only in
this trial. The trial leaves shared clock selection and PMU wake routing
untouched and requests no Linux TSENS IRQ.

After at least 300 µs of powered settling, the worker takes eight CTRL
reads with a 1000–1100 µs sleep request between reads. Scheduling and
guard checks add to the observed interval. Each sample has the full
master, lease, and LP clock checks before and after the checked
TSENS register snapshot. The measurement budget stays 400 ms and the
profile dwell stays 4000 ms. The analog command timeout remains 10 ms.
Both completed outcomes follow the existing terminal return and require
external reset and restoration. The trial performs no RF TX or RX.

### Host verification

Require one `S31_TSENS_CONTINUOUS_RESET_REQUIRED` marker for generation
1, preceded by its reset snapshot. Parse exactly eight comma-delimited
hexadecimal CTRL words from `samples`.

- From the reset snapshot, verify that CLK_CONF changed only by setting
  bit 0. Verify the marker's `clk` matches the resulting word.
- Compute the expected powered CTRL from the reset word by clearing
  bits 0–8 and bit 12, then setting bits 10 and 22. Require CTRL bit 9
  and WAKEUP_CTRL bit 30 clear throughout. Every sample with bits 0–8
  removed must equal the marker's `ctrl` and the expected powered CTRL.
- Compare `wake` with reset WAKEUP_CTRL after masking off the volatile
  over-upper status at bit 29. Compare `rate` with the full reset
  SAMPLE_RATE word, printed in decimal, and `int_ena` with the reset
  interrupt mask after clearing bit 0.
- Recompute the raw baseline from reset CTRL bits 0–7. Recompute
  `min`, `max`, and `changed` from the eight raw bytes. `changed` counts
  departures from the reset raw byte. `qualified` counts those departures
  that also exclude 0x00 and 0xff.
- Require at least two qualifying reads and zero extreme bytes for
  `raw-active`. Identical qualifying bytes are allowed. A reset-only
  sequence, fewer than two qualifying reads, or any extreme byte is
  `inconclusive`. A register or ownership guard failure aborts before
  the completion marker.
- Recompute `ready_high` from CTRL bit 8 and `ready_edge` from adjacent
  low-to-high transitions within the eight settled reads. READY is
  diagnostic and does not affect qualification. `elapsed_us` covers
  the time from the power write through the final guarded sample.

This is an empirical raw activity criterion. The continuous path still
needs physical verification. The criterion provides no evidence of thermal
responsiveness, independent conversions, or eFuse-corrected Celsius
accuracy.

## First physical attempt (not qualified)

Software: 18 new model cases, previous regressions, optimized and ASan/UBSan all passed in worker-final.log, exit 0; strict checkpatch 271 driver and 236 model lines, no errors/warnings/checks. Kernel build clean; overlay compilation emitted structural unit-address/default-cell warnings, resolved DT verified to differ only by opt-in flag and appended exact TSENS resource (0x20818000/0x1c). Codex timeout 124. XIP f7ced37fcd0cd69bd7b0b60f11407179bdf33bfd4ce2c606caa222ba6d226486 (4286156 bytes); DTB ea5f51fba99ac4e4777b224faf3e0ebf00e007b618ccfef4afc6b29876fd39d1; candidate full e20a9af45d46a24fcb8f01b063953fe610973023eabba600f4b1e1e88452db66. Orion s31-runtime-worker-tsens-measure-20261201 status=1. Boot, resource claim, PBUS and SW timing passed; at 90.022206 SW timing verified, 90.113969 powered BBPLL reg4 boundary=4 refused (second read or subsequent guard). No TSENS writes or samples reached. 80ms forward window is a plausible cause but not established because earlier analog command diagnostics are discarded; also check exact latch equality and resource guard. Terminal quarantine held; external reset/full original 16MiB digest restored; restored runtime pass, UART free. No kernel error screen matches. Session SHA 1bc61a960bbb4f5eda90ad30384194f3b63a7ac37d290956c2fc4beb6436c15d; owner aeef9dc9704d973cf93f023ff89e7594dc2c577b0dd50c5379671a3f366980ab; UART 3b88bb85571050a4de90b244644c54737a1faccf611236c2fdb2066fab4a6614; restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c; runtime 8c91f86ce60649f5ee06ab1f78c83a5c3e83db9b076de5a8701818fbef5387d4.

One identical-image repeat launched after verified external reset, fresh independent directory s31-runtime-worker-tsens-measure-retry-20261201. Only host parser corrected to accept actual inconclusive marker names for diagnostics, without passing those outcomes. No kernel changes or weakened guards. If boundary4 recurs, instrument read and guard failure reason and elapsed time; adjust bounded phase budget based on evidence, retain 10ms command timeout and terminal recovery. Do not publish first attempt as TSENS qualification.

## Repeat and timing correction

Identical-image repeat: status=1, PBUS group prestore rf_us=-20711, now=86942 deadline=89383 margin=2370, before TSENS or PBUS stores. This confirms an expired RF phase deadline in repeat, not a proven BBPLL silicon fault in first attempt. Full restore digest and runtime passed, UART free. Owner SHA4446850bc703d556384d539565e1aa30d7d7d15b09d9909f971d3b0b2d1b35fb, UART fcfed506f5bf459a4e356ba60670294abf908064b69641b1c7291f44b410a349. New TSENS-only RF budget 250ms (was100), BBPLL forward 200ms (was80), aggregate RF budget 1720ms (was1450), lease 3800ms (was3300). Preserve individual diagnostic command 10ms, inverse40ms, all register/resource guards and old profiles. Add BBPLL failure stage/fault/timing/latch diagnostics. Full model optimized and ASan/UBSan passed (18 TSENS measurement cases twice plus regressions). One checkpatch indentation CHECK remained after formatting correction; no errors or warnings. Physical retest pending. Do not mark measurement as qualified.


## Power-only timing build on hardware

Image acca95a11658edda847db73c370496e61f2fa16ea24de16c0cf1b72d97b96cdb
passed the BBPLL, PBUS, ADC, FE, DAC, clock/reset and power checkpoints.
Reset CTRL=00019480 had READY=0 and raw=80. Powered CTRL=00419480
still had READY=0 and raw=80. The measurement ended in
`inconclusive-timeout`; this was a sensor poll timeout, with no kernel
error. Full flash restoration was verified and UART was free. The guarded
sampling sequence above has yet to run on hardware.

## Physical timing-adjusted run and sampling continuation

Timing-adjusted candidate acca95a11658edda847db73c370496e61f2fa16ea24de16c0cf1b72d97b96cdb reached TSENS (prior BBPLL/PBUS/ADC/master/FE/DAC phases passed). DAC latch 002f0669 in 234us, no changed-value write. Reset CTRL=00019480, power CTRL=00419480, READY=0, raw=80 throughout, outcome=inconclusive-timeout. Orion s31-runtime-worker-tsens-timing-20261201 status1, full 16MiB restoration and restored runtime passed, UART free. Owner SHA7c3568e277aa9261adb0bb410bb7fa63bffc4cee7932438639e7200fb6058140, UART ddc676d5bb0f38c0eb41ded7a3cfe660494dd5cd272984728b11ec7c38d68700, runtime 08d88435f9446bc15a7dc67533b01ffe2888f67fe872af57dc92b3319ba9b139. Thus timing issue overcome in this boot, not statistically qualified.

Official IDF v6.2 source on Orion: esp_driver_tsens/src/temperature_sensor.c temperature_sensor_enable() enables wakeup and sample; S31 soc_caps.h confirms interrupt support and independent ADC. S31 esp_clk_tree_enable_src() LP_PERI falls through unmanaged/derived clock lookup; no shared clock writes planned. New guarded sequence: extend exact TSENS resource through SAMPLE_RATE (0x2c), enable documented CLK_CONF bit0, power with CTRL bit12 disabled and bit10 wake masked, clear INT_ENA bit0, enable SAMPLE_EN bit9, poll bounded; only if no fresh conversion and absolute full-range thresholds verified, enable WAKEUP_CTRL bit30 and poll again. Preserve clock/reset/other fields, readback after every phase. Do not write undocumented CLK_CONF bits or adjust thresholds/rate. Measurement deadline 400ms, session dwell4000ms. 36 new model cases and prior regressions both optimized and ASan/UBSan passed with ASAN_OPTIONS=detect_leaks=0 (Codex sandbox LSAN ptrace failure; timeout124). Driver strict checkpatch 439 lines zero findings. XIP 568eda71d5904d5c2b1e111495264d1d0642075834fd79298f402248c35b8133 (4286156 bytes), DTB aa2cb6d0ae89e591ab4e57f9d85fb0a78b529f4c2955e6d77dc8ec9816820cbe (12802), candidate full f15e63b092f92e01af588113306da3c95936a0a23b0aba123d3e86a50de33b59. Orion s31-runtime-worker-tsens-sampling-20261201 launched with external restore trap and host parser requiring actual fresh READY edge. No qualification claimed until completion.


## Last physical sampling boot

The preceding experimental sample/wake image reached TSENS. Reset
CTRL was `00019480`, CLK_CONF went from `00000000` to `00000001`,
WAKEUP_CTRL was `003fc000`, INT_ENA was `00000000`, and SAMPLE_RATE
was 20. Powered CTRL reached `0041847c` with raw `7c` and READY 0.
The sample phase went from `0041847c` to `0041867d`. The wake phase
started and ended at `0041867c`. READY stayed low throughout. The
earlier build without CLK_CONF bit 0 had held raw `80` constant.
The full restored digest matched and the restored runtime passed.
These observations motivate the powered raw read checkpoint. They
leave READY semantics and the source of individual raw changes open.

## Physical continuous raw checkpoint — 2026-12-01

Orion `s31-runtime-worker-tsens-continuous-20261201`. XIP d343589077dbecff974179f68caca3e54ed16de73e24dea2f9d73f97689673aa (4286156 bytes), DTB aa2cb6d0ae89e591ab4e57f9d85fb0a78b529f4c2955e6d77dc8ec9816820cbe (12802), candidate full f27a36de4dafef4337391cb31dfb1e7b80f27e172d11dc651c736256da6cbf29; transport fd6db90665a440a118fc612987766acac24043a3d15e1685b1fb959f8413d53b, delta 4a3f1bb2c28ccf9455a214f0f3cbffe7a38ea2a992589b9891a8ed95c6babb37. All 106 continuous model cases and previous regressions passed optimized and ASan/UBSan (leak detection disabled for sandbox); strict driver checkpatch zero findings after string formatting; clean incremental build. Codex timeout124 but completed implementation/model. Physical reset CTRL=00019480, CLK_CONF=00000000->00000001, wake=003fc000, INT_ENA=00000000, rate20. Terminal outcome=raw-active count=8 baseline_raw=80 min=7a max=7a changed=8 qualified=8 ready_high=0 ready_edge=0 elapsed_us=164085 ctrl=00418400 clk=00000001 wake=003fc000 int_ena=00000000 rate=20; samples=0041847a repeated eight times. Independent host parser recomputed all fields and returned S31_TSENS_CONTINUOUS_PHYSICAL_PASS, MASTER_TERMINAL_CAPTURE_RC=0. Overall script FINAL_STATUS=1 solely because the final grep still requested obsolete S31_TSENS_MEASURE_PHYSICAL_PASS. Preserve original status and logs; corrected script gate rechecked offline, not a second physical run. Full original 16MiB digest, restored runtime and UART free confirmed. Session SHA1ce279ec462ec3f57b4a39ae9df7a43c28e984bf9fbe3ebaca741933b22c754e, owner 7e8810bda2f9260852b4397ca4d536326df9f8f1b20ee6c54967e5f76231bf50, UART 2a9ee3bd3969aa5e0236100055d8413a1ad173797161e3d4cd8b0768e2a80f52, restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c, restored runtime c92daf3035516e913addbcccb90ffb8092fd5b225a9d243315d19d288f262f5a. Functional raw-active checkpoint accepted for v0 progression, not proof of independent conversions, temperature accuracy, thermal responsiveness or READY semantics. No RF TX/RX. Next: guarded RC code measurement, then filter programming and RFPLL, preserving terminal reset discipline.
