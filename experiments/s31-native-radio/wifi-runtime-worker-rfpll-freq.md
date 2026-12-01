# Native S31 fixed-frequency RFPLL diagnostic

The default-off overlay `wifi-runtime-worker-rfpll-freq.dtso` adds
`esp,phy-rfpll-freq-trial` on top of the CHGP overlay and its existing
profile chain. The same worker invocation enters the frequency stage
after verified CHGP success at selector `f7ff`, route `2004` and the
independently read back RFPLL reg 15 latch. The stage requires a checked
40 MHz XTAL. Channel 6 (2437 MHz) is a fixed diagnostic choice. The
word `0x189dddd` assumes zero correction. No AP or scan result is used.

The worker isolates each slave before selecting the next. Master 1 uses
RFPLL slave `0x62` with active-low selector bit 5 and route bit 7 clear,
and SDM slave `0x63` with active-low selector bit 4 and route bit 6
clear. The route word stays at `2004`. Guarded masked updates prepare
RFPLL regs 11 and 2, load the SDM word into regs 3–6 with reg 0 bit 3
cleared and then set, and restart calibration with the RFPLL reg 0 bit
6/5 pulse sequence. Changed bytes are independently read back. Consecutive
reads of the same address are separated by a passive alternate read so
the command echo can demonstrate a fresh transaction.

The frequency profile uses a 23-second lease and reserves 8 seconds for
this stage. Polling permits at most 32 reg 7 samples, each after a delay
of at least 20 µs, and leaves 500 ms in the phase for guarded selector
restoration. The existing per-command limit is 10 ms. The worker restores
TSENS selection while the guard and deadline permit it. The terminal
quarantine and external-reset requirement apply on success and failure.

## Reading the result

- `S31_RFPLL_CHGP_RESET_REQUIRED` retains its existing charge-pump
  evidence. The frequency stage emits `S31_RFPLL_FREQ_RESET_REQUIRED`.
- `programmed=1` means the ordered programming and restart completed.
  `done=1` records observed RFPLL reg 7 bit 1. `low_to_high=1` records
  a baseline or sampled low followed by high. A baseline already high
  followed by a high sample yields `done-observed` with no fresh
  calibration evidence. CAL DONE alone cannot establish PLL lock.
- After DONE, the worker independently samples SDM regs 3–6 and reads
  RFPLL regs 5, 7 and 12 as raw capacitor evidence. The read counts
  identify valid fields. Timeout skips these final samples. The route
  and selector fields show the last tracked context. A guard failure
  can prevent selector restoration.

The [offline preflight](../../docs/esp32s31/NATIVE-WIFI-RFPLL-FREQ-PREFLIGHT-20261201.md)
records the source evidence and the open init1, XTAL duty, command RAM,
SAR and FE dependencies. Actual oscillator correction, hardware
calibration behavior, PLL lock criteria, capacitor correction and
RX readiness remain unqualified. The profile keeps TX and RX disabled
and confines writes to the listed analog registers and selector bits.

## Physical attempt — 2026-12-01 — NOT QUALIFIED

Kernel experimental candidate ae298a6824722877d250df58c9cb08acc6046d97;
last physically approved kernel remains 0e57b7f857d947289c852928a97496fce8dcd8dc.
Orion s31-runtime-worker-rfpll-freq-20261201; build evidence
Linvora runtime-worker-rfpll-freq-35. Codex timeout124 after saving edits
and successful optimized and ASan/UBSan worker regressions (14 new
frequency cases, 52 CHGP cases, all existing tests); strict checkpatch
0 errors/warnings/checks. XIP build clean and DT diff only frequency opt-in.
XIP d5407f51b38e410ed94ca2443493285f7d557b6b6bb7b577a5cd77d34ae686bc
(4294348 bytes), DTB 6fab59427a8de1bfcdd92fb6ac826cad5fc9bb7b719def33fcf337e334e475e3
(12954 bytes), full candidate 9f5270226f0442c27657bc8dcc5eabeb499eddde14856b2d472dd0ec6afd35d1.
Original baseline and full candidate digest verified on chip. Both harts,
restricted access and inhibition checks passed. CHGP repeated code9,
derived19, final73, latch00730f62; baseline89, edge0, 25 commands.

New stage reached RFPLL restart after SDM masked writes and changed-byte
readbacks. Exact failure evidence:

```text
modem-worker bias clock drift fe400=000001e7/000001e7 fe800=00000007/00000007 pmu1c=5dc00000/5dc00000 ana18=2100e448/2900e448 pmu208=c0000000/c0000000
modem-worker master=1 cmd=01080062 before=00280062 status=01080062 sampled=1 stage=postcheck fault=bias-resources poll_us=302
S31_RFPLL_FREQ_RESET_REQUIRED generation=1 outcome=refused stage=restart channel=6 mhz=2437 word=189dddd programmed=0 baseline=03 polls=0 first=00 last=00 status= low_to_high=0 done=0 sdm_reads=0 sdm=00000000 cap_reads=0 cap5=00 cap7=00 cap12=00 commands=35 route=00002004 selector=0000ffdf
S31_MASTER_TERMINAL_FAULT_RESET_REQUIRED attempted=2
```

The command echo confirms the write of RFPLL slave 0x62 reg0=08
after reg0=28, but postcheck failed; no independent post-write byte
readback, no completion poll or final SDM readback. Do not claim
programming complete, fresh calibration, actual 2437 MHz LO, lock or RX.
The autonomous ANA+18 change is bit27 only: the pinned ESP-IDF
i2c_ana_mst_reg.h defines bits31:24 as RO ANA_STATUS0 and bits23:0
as RW ANA_CONF0. Configuration remains 00e448. Bit27 cleared during
RFPLL reg0 bit5 clear, previously also low at vendor RF-off hooks.
Its exact semantics are unknown. This is a new physical observation,
not proof of lock. Guard correctly quarantined, no further sequence
or replay. Host wrapper returned1 on terminal guard refusal; exact
fault evidence is in raw UART, not owner.log (dmesg not collected
after failure).

Full original 16MiB digest restored, restored Linux and UART free
confirmed; FINAL_STATUS=1 is the test failure, not a rollback failure.
Evidence SHA256: session
1bc61a960bbb4f5eda90ad30384194f3b63a7ac37d290956c2fc4beb6436c15d,
owner b81455af49be2910c6affdb31226db1922610327a702ab0a774da0afba3e2e9f,
UART d1a6a1bb0f75bb1544cad66e35d6b4046aa201966fecfcad361500a2565c1930,
restore digest log 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c,
restored runtime 422e68e4de48620488dd7da9a913701a3781111e87c4cd4af2c7cbf2640b7938.

## Bit 27 tracking in the follow-up candidate

The frequency stage starts with strict ANA+0x18 `2900e448` after
successful CHGP. Only the RFPLL reg 0 bit 5 clear step can arm the
exception. It requires the live master 1 latch `00280062`, selector
`ffdf`, route `2004`, strict ANA and the existing guards at the store
of `01080062`. A skipped write opens no window. The full fresh write
echo must match before the existing postcheck can observe either
`2900e448` or `2100e448` in its stable double sample. That full word
is provisional through the independent `00000062` read and its guard
checks. A fresh byte `08` commits the observed word. With no clear,
the guard continues requiring `2900e448`.

Both full-word guard paths enforce the exact provisional or verified
word at their normal boundaries. They refuse a late clear, a split
sample, drift in any other bit, or a return to `2900e448` after
observing `2100e448`. The existing power, FE, owner, lease, hart,
TSENS, route and sibling checks still apply. A command or readback
fault ends the sequence. ANA drift or an unverified write suppresses
selector restoration, and terminal quarantine still requires an
external reset.

Preserve raw UART for refusal evidence. The ANA fault line identifies
the phase, guard boundary, slave command word (zero for selector
operations), observed word, expected word and verified word.
`S31_RFPLL_FREQ_RESET_REQUIRED` reports `ana_observed`, the boundary
sample or most recent ANA fault word (zero until one is recorded),
and `ana_verified`, the strict starting reference until independent
readback confirms the observed word. On success the master terminal
marker reports that verified word as `ana18`. Earlier profiles retain
their existing markers.

Bit 27's source, relationship to CAL DONE, and reassertion timing remain
unresolved. This candidate has model coverage. Physical repeatability,
calibration behavior and independent PLL lock or frequency evidence
remain unqualified.

## Second physical attempt — exact reassertion boundary (2026-12-01)

Kernel candidate `138462e094b1675db9b1e1ee62ea0dcb82c83cb6`.
The last qualified CHGP anchor remains `0e57b7f857d947289c852928a97496fce8dcd8dc`.
The 26 frequency and 53 charge-pump model cases passed in both
optimized and ASan/UBSan runs; strict checkpatch and incremental
XIP build passed. DTB unchanged. Candidate XIP SHA256
`6a7e1157b68ba9d7b3e724c8407c0bf629fd5490fad58ad3259ac806fd1883b6`,
full image SHA256
`385fc01ad08510f49134bb73fde1f9312db59aa3bfa9d43530a62d384dbb1050`.

On Orion, `~/source/build/s31-runtime-worker-rfpll-status-20261201`,
baseline and candidate full-flash digests passed; restricted access,
two harts, owner claims and inhibition passed. CHGP repeated code 9,
derived 19, final 73, 25 commands, latch 00730f62. The frequency
diagnostic advanced from the previous 35 to 43 command attempts.
The bit5-clear write and its independent byte readback completed;
the committed ANA word was 2100e448. Bit5-set subsequently passed.
At the bit6-set write, the fresh controller echo was accepted,
then the postcheck refused the previously unqualified reassertion:

```text
phase=restart-bit6-set boundary=postcheck cmd=01680062 fault=bit27-reasserted observed=2900e448 expected=2100e448 verified=2100e448
master=1 cmd=01680062 before=00280062 status=01680062 sampled=1 stage=postcheck fault=bias-resources poll_us=280
outcome=refused stage=restart-bit6-set channel=6 mhz=2437 word=189dddd programmed=0 baseline=03 polls=0 ... commands=43 route=00002004 selector=0000ffdf ana_observed=2900e448 ana_verified=2100e448
```

No independent byte readback of 68, final SDM readback or DONE
polls occurred. Terminal quarantine requested external reset.
This is evidence for one exact reassertion boundary, not a
calibration or lock pass. The original full 16MiB digest and
restored runtime passed; UART free; FINAL_STATUS=1 records
the deliberate diagnostic refusal, not a rollback failure.
The fault evidence is available in terminal-dmesg.log and raw UART.

Evidence SHA256:
- session.log: `1bc61a960bbb4f5eda90ad30384194f3b63a7ac37d290956c2fc4beb6436c15d`
- owner.log: `7e77bc20d81ed85d39841a6a3d6735675d91b3e4cbf086d3e8a20ecdaa51ee98`
- candidate.uart: `efe1cecfe574ba742bb987c32af9501e741cfa94512e77d51d7fa3e672c65984`
- terminal-dmesg.log: `9e44ab0a894097288480295bac62b468c77c8d04979928aa3cf1ea30367245d0`
- restore-verify.log: `393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c`
- restored.log: `e4f2b00a581541e466156837fa26dc523ac414e70d2350b2cd31f94fa170f434`

Next: qualify a second narrowly scoped provisional transition
2100e448 -> 2900e448 only after the actual fresh RFPLL reg0
28 -> 68 write (01680062), with the first verified clear,
exact route/selector and unchanged resources required. Commit the
new expected word only after independent 68 readback; test both
edges, off-stage return, stale or wrong readback, other-bit drift,
lease/resource loss and old profiles. Then poll reg7 and verify
SDM and cap snapshots. Preserve no-edge vs sampled fresh DONE
distinction, and do not infer PLL lock or enable RX/TX.

## Paired restart transitions and fixed channel programming — physical PASS

Kernel `f0004be4e75d2a2fc0517adbf585b49c64874ff0`, experimental
branch. Model: 49 frequency cases and 53 charge-pump cases in both
optimized and ASan/UBSan runs; all earlier regressions and strict
checkpatch passed. Codex timed out after saving code and tests;
independent rerun and incremental build passed. XIP SHA256
`d94fd88b34d8a657df95986afcb2461c87ab82677a7967431b7bdb283030ecfc`,
DTB unchanged `6fab59427a8de1bfcdd92fb6ac826cad5fc9bb7b719def33fcf337e334e475e3`,
full image `305bf19219d250941edd99da0842cc73dc9ea3461e535a4bb091400929c6fa4a`.

First boot of this exact image (Orion
`s31-runtime-worker-rfpll-paired-20261201`) stopped before RC:
TSENS returned eight reset-value 80 samples, outcome inconclusive.
No RFPLL frequency commands executed; full original flash and
normal Linux runtime restored. Preserve first-boot evidence:
terminal-dmesg SHA256
`80f06466d118b4e01b318d9061c4c0136aa0b5ed0c2d5dc37e17e4cba9af2202`.
Identical-image repeat (Orion
`s31-runtime-worker-rfpll-paired-retry-20261201`), FINAL_STATUS=0:
TSENS 82 (8/8), RC code29, 18 filter readbacks, CHGP code9
derived19 final73. Both restart writes independently verified:

```text
phase=restart-bit5-clear write=01080062 read=00000062 byte=08 before=2900e448 after=2100e448 edge=1
phase=restart-bit6-set write=01680062 read=00000062 byte=68 before=2100e448 after=2900e448 edge=1
outcome=done-observed stage=restore channel=6 mhz=2437 word=189dddd programmed=1 baseline=03 polls=1 first=07 last=07 status=07 low_to_high=0 done=1 sdm_reads=4 sdm=313bbb25 cap_reads=3 cap5=0b cap7=07 cap12=02 commands=52 route=00002004 selector=0000f7ff ana_observed=2900e448 ana_verified=2900e448
```

Independent host checks passed, including SDM reconstruction,
restart readbacks and terminal marker. CAL DONE already high
before restart; no new DONE edge captured. No independent LO
frequency/lock measurement, no RX/TX or beacon demonstrated.
Physical programming/readback milestone accepted, not full RF
qualification. Full original flash digest, restored Linux on both
harts and UART free verified. Previous CHGP anchor preserved.

Evidence SHA256 (successful repeat):
- session.log: `858e0572dca38f1cb1045be73bc35fe229160d9a867484edf42c6b49c3b56ec9`
- owner.log: `b178dc99a7fb6fee7e9fe7a8f6a936c92012e79e7f56669b5a2e8ab15ccabc62`
- terminal-dmesg.log: `63b065fa17f56fde63f3add6a05c01b9f3884396709e5651b08ef33b93a61f6c`
- candidate.uart: `b072e5e0e138c3195603c2717402d8dad3a22973dabd4aadb9a9323f08c9c152`
- restored.log: `bffa73a53d94bcc9e6a6afa6a33f8529ccd295353de70f9180ca4ac0f35be44b`
- restore-verify.log: `393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c`

Next: prioritize first beacon rather than exhaustive analog
qualification. Audit and implement minimum vendor-evidenced
capacitor correction / channel table / sequencer, FE and RX
dependencies. Keep hard guards (ownership, clocks, power,
resource bounds, timeouts, SMP, no unqualified TX). Record RO
status and TSENS activity limitations as qualification backlog;
do not claim measurements not made. Any opt-in relaxation must
preserve actual hardware/resource safety and explicit outcome.
Linvora disk at 847 MiB free after build; inspect and recover
space before further builds, preserve source and evidence.
