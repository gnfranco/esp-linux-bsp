# Native Wi-Fi ECO0 — refinement backlog and evidence index

Goal of v0: first passive beacon at a fixed channel under native Linux, with SMP preserved. Experimental boot-scoped profiles, explicit opt-in, external reset recovery; no production readiness claim. Do not mistake equality of selected register snapshots for complete hardware equivalence. Maintain this living index as each physical checkpoint lands. Separate observation, inference, implementation choice and unqualified behavior. Retain failed captures and hashes; never rewrite a failed qualification as a pass.

| ID | Open question / observed fact | Required later refinement | Evidence |
|---|---|---|---|
| R01 | ANA CONF0 bit6 persists over vendor RF off/on; reset paired recovery passed; live inverse unknown | Obtain field contract, reset scope and supported shutdown sequence; test warm/cold resets, failure recovery and normal lifecycle | NATIVE-WIFI-ANA-MASTER-20261130.md; NATIVE-WIFI-MASTER-TERMINAL-20261130.md |
| R02 | Native PBUS partial group differs from full vendor prefix, SW timing restored to 42 vs vendor 84, selector/route and latch differences | Establish minimum necessary prefix versus required hardware-master timing/arbiter, avoid copying irrelevant vendor operations; quantify effects on calibration and RX | NATIVE-WIFI-PBUS-GROUP-20261130.md; NATIVE-WIFI-REGI2C-TIMING-20261130.md; NATIVE-WIFI-ANA-MASTER-20261130.md |
| R03 | Native ADC digital works with qualified BBPLL read, no extra slave writes; vendor redundant write/latch difference | Establish analog ADC and calibration requirements; characterize sampling, temperature and error cases | NATIVE-WIFI-ADC-DIGITAL-20261130.md; NATIVE-WIFI-POWERED-BBPLL-REG4-20261130.md |
| R04 | FE+40c predicted e007 vs observed 7; +438 predicted 60000000 vs e0000000; +420 predicted 57 vs 0. Cause unknown; no self-clear/RO conclusion | Obtain field definitions, observe immediate and delayed readbacks with bounded capture; distinguish command/status/alias/autonomous changes; do not force values from endpoint alone | NATIVE-WIFI-PWDET-FE-INVENTORY-20261201.md |
| R05 | LP AON+68 RTC_SAR2_PWDET_CCT RW[2:0], vendor 0->4; native not observed yet | Audit syscon ownership and SAR consumers; read native baseline; qualify narrow update and effect separately if not already established | NATIVE-WIFI-PWDET-FE-INVENTORY-20261201.md |
| R06 | Native 12 FE entry words match vendor; new forward writes pending | Compare intermediate and final states; distinguish partial PWDET/FE from full vendor initialization; preserve omitted/repeated store list | NATIVE-WIFI-PWDET-FE-INVENTORY-20261201.md |
| R07 | Charge-pump routine observed, independent RFPLL lock not proven; temperature/RC/filter/command-memory phases pending | Capture calibration poll completion, actual lock criterion and valid channel; qualify receive with TX disabled | NATIVE-WIFI-ANA-MASTER-20261130.md |
| R08 | External RTS recovery and full flash digest verified; no induced capture-hang or every bus stall recovery | Exercise independent recovery fault cases; verify reset domain behavior, clean release, suspend/resume, concurrency and both harts | NATIVE-WIFI-MASTER-TERMINAL-20261130.md |
| R09 | Diagnostic worker carries large exact snapshots and long checked leases | Once functional, profile latency, reduce redundant checks with proven invariants, design normal kernel ownership/runtime PM and IRQ/data path, add production regression coverage | All native worker checkpoints |

Current published anchors: Linux 167ba730cb90bc680e264b8908f71bcea9da30de; BSP inventory ff7b2d5971e711c34db90851820a3d7e5ece4c11. Native inventory passed physically 12/12, original flash and Linux restored. Vendor FE prediction test failed with useful valid paired observations; recorded separately. Forward profile under development, not physically qualified. This backlog is not a gate requiring all items to be closed before first passive RX; it is a record for later refinement, except where an unresolved item blocks safe bounded operation or valid evidence.

Physical partial PWDET/FE passed on 2026-12-01 (13 stores, all endpoint words, full flash restored). Linux c55458839c9e8f179179caaf91914c69bfb950a7. R04/R05 remain open; R06 partial checkpoint complete, full FE remains open. See NATIVE-WIFI-PWDET-FE-PARTIAL-20261201.md.

R05/R07 follow-up is the default-off [analog prerequisite inventory](NATIVE-WIFI-ANALOG-INVENTORY-20261201.md).
It extends the qualified partial endpoint with guarded FE, TSENS clock/reset and SAR2 control snapshots and live ANA context. Orion acquisition and the targeted vendor calltrace are pending. First passive beacon remains the target.

R10 — TSENS raw-active checkpoint passed physically (8/8 settled raw 0x7a vs reset0x80, READY0). Host marker passed, original wrapper returned1 due obsolete marker grep; original evidence preserved. Restore digest/runtime passed. Later qualify READY semantics, IDF oracle time series, thermal response, eFuse calibration and supported live shutdown. See NATIVE-WIFI-TSENS-MEASURE-20261201.md. R07 RC/filter/RFPLL remain open; R10 is not a blocker for v0 functional progress.

Published Linux TSENS checkpoint: 8a1d80d413bea1b039642c41fbd6f46d5e5930f1.

R11 — RC read-completed physical checkpoint passed, code29 and six derived values 26,9,10,8,22,12; 30 checked commands, cleanup masks correct, entire wrapper status0. Later establish independent fresh-conversion evidence, RC distribution and filter response; next program filters from runtime code. See NATIVE-WIFI-RC-MEASURE-20261201.md. R07 RFPLL and RX remain pending.

Published Linux RC checkpoint: 700de7d8a0f76571c2ab5030952c0f07a5c1ce3b.

R12 — Filter programming physical checkpoint passed 18/18 changed registers, 54 commands and independent readback, code29 repeated. Response in frequency, full init1, RFPLL synchronization and RX unqualified. See NATIVE-WIFI-FILTER-PROGRAM-20261201.md. R07 remains open.

Published Linux filter checkpoint: b013eca62553becb210571dfbac62d660dd6e741.

R13 — RFPLL charge-pump functional checkpoint passed physically: status89, code9, derived19, final73, 25 commands, exact vendor endpoint 00730f62; complete restore/status0. Baseline89, low_to_high=0: fresh conversion and PLL lock unproved. Partial init1 only RFPLL slave; remaining init1 dependencies and frequency/cap calibration require investigation. See experiments/s31-native-radio/wifi-runtime-worker-rfpll-chgp.md. R07 still open for PLL lock and RX.

Published Linux RFPLL checkpoint: 0e57b7f857d947289c852928a97496fce8dcd8dc.

R07/R13 follow-up — [RFPLL frequency preflight](NATIVE-WIFI-RFPLL-FREQ-PREFLIGHT-20261201.md): direct SDM and ordered masked-operation model passed eight host test groups (all 13 channels). Separate hardware sequencer completion, RFPLL calibration DONE and PLL lock. No new hardware writes, no RX, no change to physical checkpoint. Next isolate reference direct-frequency calibration and qualify its prerequisites before enabling a new guarded native profile.

R14 — Fixed-frequency native diagnostic, physical attempt NOT QUALIFIED.
Host tests 14/14 in optimized and ASan/UBSan, build clean. CHGP repeats
prior result; SDM sequence reached restart; RFPLL slave0x62 reg0 write
28 -> 08 caused ANA+18 RO bit27 to clear (2900e448 -> 2100e448).
Exact postcheck refused and quarantine preserved; no DONE poll, final SDM
readback, lock or RX. Full original flash and runtime restored, UART free,
FINAL_STATUS=1. See [attempt evidence](../../experiments/s31-native-radio/wifi-runtime-worker-rfpll-freq.md).
Experimental kernel candidate ae298a6824722877d250df58c9cb08acc6046d97,
last qualified anchor unchanged 0e57b7f857d947289c852928a97496fce8dcd8dc.
Next narrowly track verified RO status transitions during restart,
retain strict guards elsewhere, validate actual status and rerun.
