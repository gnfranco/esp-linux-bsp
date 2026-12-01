# Native partial PWDET and FE reset checkpoint

This experimental profile advances the passive-beacon bring-up through a
guarded digital prefix with TX and RX forced off and hardware frequency
changes inhibited. Start with Linux `167ba730cb90bc680e264b8908f71bcea9da30de`
and BSP `ff7b2d5971e711c34db90851820a3d7e5ece4c11`. Append
`wifi-runtime-worker-pwdet-fe-partial.dtso` to the physically qualified
[master and inventory stack](NATIVE-WIFI-PWDET-FE-INVENTORY-20261201.md).
The default-off property `esp,phy-pwdet-fe-partial` requires both profiles.
It uses the same mediated worker entry and reset recovery as the master trial.

The 12-word entry image must exactly match the native capture and vendor
PWDET-entry column. Five stores reproduce the digital PWDET order. Eight
more set FE+0x894 bit 20, set FE+0x408 bits 25 and 26 individually, clear
FE+0x444 bit 8, replace the FE+0x408 high byte with 0xa0, set FE+0x40c bit 2,
clear FE+0x444 bit 11, and set FE+0x86c low byte to 0x04. FE+0x448 already
holds 0x16100003 and is checked throughout. FE+0x40c bits 13–15, FE+0x438,
and FE+0x420 are deferred pending direct field evidence. The expected partial
endpoint has FE+0x438 at zero where the vendor observed 0xe0000000. This
checkpoint leaves RX inhibited and establishes only the partial FE endpoint.

LP AON `0x20701068` is the documented RTC_SAR2_PWDET_CCT field, RW bits 2:0.
The existing phandle resolves to the 0x400-byte LP AON clock/reset syscon
used by the Linux clock driver. The bench reserves the dedicated ADC
aperture and verifies its quiet baseline and the fixed-boot LP/PAU inhibits.
Its shared LP AON regmap and scoped grant do not establish write ownership
for the PWDET field, so the sequence leaves it untouched.

Two exact 12-word passes bracket each store boundary with the live master
guards, including restored PBUS, ADC, RF power, ANA, clocks, TX/RX and
frequency inhibit. PBUS+0x894 must read exactly zero through PWDET and
exactly 0x00100000 after its FE store. The rest of the PBUS guard is shared
with the prior profiles. Each attempt is recorded before its store, and
any drift or deadline ends the trial. Exact readback detects wrong echoes
and dropped changing stores. A dropped equal-value FE+0x444 bit 11 clear
cannot be distinguished from an accepted store by register readback.

Only this profile adds a 400 ms phase budget and increases the initial
lease dwell from 2300 ms to 2700 ms. The worker admits the phase only
when the lease has room for the phase plus the inherited reserved window.
Neither deadline is extended during the phase. The master terminal
owner is already pinned before the first FE store. Both success and
failure require reset, with no inverse or replay.

On a future physical run, capture the `entry`, `pwdet`, and `partial-fe`
word dumps and require `S31_PWDET_FE_PARTIAL_RESET_REQUIRED` with 13 stores
and `S31_MASTER_TERMINAL_RESET_REQUIRED` in the same generation. Compare
the partial FE image with the qualified table and the omissions above.
Confirm the next fresh inventory returns to the 12-word baseline.

## Physical result — 2026-12-01

Orion s31-runtime-worker-fe-partial-20261201: exact entry, PWDET and partial-FE 12-word endpoints; generation=1, stores=13; both terminal markers passed. PWDET+808 00184008 -> 00284508; +810 07072700 -> 0f0f0fff; +814 004f1757 -> 00ff0f64; +818 000005a8 -> 0000aaaa. FE +408 c0000000 -> a0000000; +40c 3 -> 7; +444 100 -> 0; +86c 26240c02 -> 26240c04; +894 0 -> 00100000; ADC +448 remains 16100003. FE+438 remains 0 rather than vendor e0000000; +420 and disputed +40c command fields omitted, LP AON SAR2 field untouched. Equal-value writes verified by sequence/count and subsequent reads, not independent bus trace. No full FE readiness, RX, RFPLL lock or temperature/RC calibration claim. Corrected mask at FE+808 from fff0 to ff0 after model detected lost bit14; preserves original 4000, matches physical endpoint. Codex timeout 124; 125 new scenarios and prior regressions passed optimized and ASan/UBSan (LSan disabled). Strict checkpatch clean; XIP build no warnings. Full original 16MiB digest, restored Linux SMP/USB/Ethernet, UART free; FINAL_STATUS=0. One native cycle, no injected hang or fresh inventory following this trial yet.

SHA256 XIP f4052246faf6473772ec9c08e9f01742520525f724a5162a6c7cea09bc1c6250; DTB 22be6cb83cc23b64320b4aab1b657183906677ce3cdd8e8afe771d6bd44bb15d; full candidate 4139bee5b55ac286ce99a3417af472bd7db262f37dfbfabeb2ec452da9e5059d; session 1a20f59050490645ea94c2a361b84928e14264c9d87fca11a1c21a0c3e656917; owner 2dcc984f8c9ba457ca57a2ff6adc417d634cbbca8638f96a90f504f1d2a34e79; UART 13f21efdf5a677f06ab1b979e6f60c8b9f794fe000f3da97530a59551e7674c8; restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c; runtime 14bf94b5690098f0642bd0424766e4781bda56f55e0771c8025bea2c01f73b43.
