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

Next: admit only the documented RO bit27 transition at the exact
restart command under the frequency-only profile, keeping low24,
all other upper bits, route/selector, owner, lease, harts, FE and
power invariants unchanged. Establish stage-specific observed state
tracking, not a blanket mask; capture immediate and bounded delayed
samples around bit5 and bit6 restart and reg7 DONE. Require matching
command echo and readback, reject unrelated status drift, and log any
return of bit27 without labeling it lock. Add model tests injecting
the exact transition plus off-stage and other-bit failures. Update
terminal marker/parser to report actual tracked ANA status rather
than an unconditional 2900e448. Keep old profiles strict.

Full original 16MiB digest restored, restored Linux and UART free
confirmed; FINAL_STATUS=1 is the test failure, not a rollback failure.
Evidence SHA256: session
1bc61a960bbb4f5eda90ad30384194f3b63a7ac37d290956c2fc4beb6436c15d,
owner b81455af49be2910c6affdb31226db1922610327a702ab0a774da0afba3e2e9f,
UART d1a6a1bb0f75bb1544cad66e35d6b4046aa201966fecfcad361500a2565c1930,
restore digest log 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c,
restored runtime 422e68e4de48620488dd7da9a913701a3781111e87c4cd4af2c7cbf2640b7938.
