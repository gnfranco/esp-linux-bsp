# Native PHY analog-master checkpoint — 2026-11-30

Linux `fe93a2cca19d51759f2d61b229a7c31472130a28`, BSP
`acf91f2ca069e295c6a0df373de66045eeb0a493`. The two-hart digital ADC
qualification and its artifact hashes are in
[NATIVE-WIFI-ADC-DIGITAL-20261130.md](NATIVE-WIFI-ADC-DIGITAL-20261130.md).
Defer the combined ADC/master trial. The local evidence leaves both
edges of ANA+0x18 bit 6 semantically unresolved, including whether
they affect an autonomous requester, reset, or another internal state.

## Evidence at the boundary

- The cached ESP32-S31 `components/soc/esp32s31/include/modem/i2c_ana_mst_reg.h`
  is pinned by `phy-regi2c-sources-11/sources.tsv` (Git blob
  `db13a1194953b33f2abf2016b920de16f4f7852a`, SHA256
  `5e280fafac6ac82f241d7f2a22f04f06ae539e245d11fe6f9db9620c6ee99808`).
  ANA_CONF0 at +0x18 has [23:0] RW, reset value `00e408`, and [31:24]
  RO status. The header has no subfield for bit 6. The nearby
  `REGI2C_ULP_BIT_MASK` applies to the shifted CONF1/CONF2 slave
  selectors. The +0x2c arbiter-disable and HW timing fields are separate.
- ECO0 ROM `phy_i2cmst_reg_init` body at `0x2f8276c4` reads
  `0x2010f818`, writes `(word & ~0x600) | 0x400`, reads again,
  writes `word | 0x40`, and returns. There is no intervening branch,
  call, delay or status poll. Both store instructions execute even
  when the first value compares equal. The physical vendor pair
  `2900e408 → 2900e448` shows a stable sampled upper byte `29` and
  [10:9] already at `0x400`. It cannot distinguish an effect of an
  identical first store from an effect of the second, or expose an
  internal transient between snapshots. A future Linux experiment
  omitting the first store must qualify that single-edge behavior.
- Vendor entry forces TX/RX off, resets the frequency module,
  disables hardware frequency setting, then calls
  `phy_i2c_master_reset` before RF initialization. The shutdown ROM
  body at `0x2f8260d0` takes the installed lock callback, checks bit
  26 in ANA+0x00/+0x04, conditionally writes `0x04000000` and waits
  for bit 26 to clear, then tail-calls the unlock callback. The
  captured routine has no ANA+0x18 access. The frequency disable
  sets FE+0x1c bit 31 and delays 2 µs. The separate frequency wait
  checks FE+0x28 bit 8. This describes one request path.
- The fixed Linux image and bench mutex constrain software access.
  Exact resource claims, LP inhibit, PAU reset and clock checks, and
  saved SAR checks support that reservation. SW CTRL BUSY bit 25,
  SW burst status and the enabled arbiter are sampled observations.
  The evidence lacks a verified request inhibit or idle signal for
  every relevant powered hardware request source. See
  [REGI2C timing qualification](NATIVE-WIFI-REGI2C-TIMING-20261130.md)
  and [powered BBPLL reference](NATIVE-WIFI-POWERED-BBPLL-REG4-20261130.md).

## Minimal vendor capture

Use the pinned SDK `08e0d30a74ad0bfd5a34933142b80f45619ee410` and
ECO0. Reuse the qualified public Wi-Fi API reference flow on an
equivalent bench, with an uninstrumented control using the same build
inputs. Retain the watchdog and run normal init/start/stop/deinit
without scan or association. Official calibration may emit RF. Verify
the linked call site and ABI using the existing
`experiments/s31-native-radio/vendor-phy-oracle-rfpll` wrapper as the
starting point. Record SDK, ROM, ELF and app hashes, hart, caller,
cycle timestamps, stage and calibration result. Keep the first RF-init
pair distinct from later invocations. Buffer fixed records in RAM and
print after the normal API flow. For a shared bench, retain verified
whole-flash recovery and post-recovery Linux and peripheral checks.

1. Take two fixed read passes immediately before and after the
   original `phy_i2cmst_reg_init`, within the existing powered
   window between ADC and PWDET. Capture ANA+0x00/+0x04 controller
   words, +0x08/+0x0c software configuration/status, +0x10/+0x14 burst,
   +0x18/+0x1c/+0x20 full configuration/status, and +0x24/+0x28/+0x2c
   timing/arbiter. Capture FE+0x1c/+0x28 frequency controls/status,
   +0x448 ADC, +0x884/+0x88c/+0x890 PBUS, and a gated RF/PMU,
   LP/SYS clock and SAR/PAU context snapshot. Use only qualified
   readable apertures with clocks available. Record available
   documented request-enable, request/acknowledge or reset indicators
   for the relevant masters if the vendor identifies those signals.
2. Expect the prior vendor pair `2900e408 / 2900e448` at +0x18,
   ADC `16100003` on both sides, +0x08/+0x0c both `07000000`,
   burst status `40000001`, powered RF_PWC upper half `ffff`,
   timing `84/84/84`, master latches `01630466/005b0063`, selector
   `00ffff7f`, route `0003fa04`. Require repeatability within
   each boundary and record all deviations. For newly sampled
   fields, retain raw values and compare against the paired boundary
   and control. These are vendor expectations. The Linux powered
   checkpoint uses narrow route `4` and restored timing `42/42/42`.
3. If non-intrusive on-chip trace is available, time-correlate the
   two original stores at `0x2f8276d4` and `0x2f8276e0` with
   actual HW-master request/acknowledge, bus activity and relevant
   reset signals. A CPU MMIO trace timestamps the stores but cannot
   supply internal activity on its own. Preserve the normal timing
   between stores. If those activity signals are inaccessible, report
   the gap explicitly. Extra endpoint reads or debugger stops would
   leave short or latent effects unresolved.
4. Sample the same bit and any qualified activity/reset indicators
   at normal powered shutdown before the clock disappears, and
   again at the first valid clocked boundary on the next official
   initialization. Attribute any observed clear to the actual
   operation. A clear after power loss establishes reset behavior
   only. Keep the reference capture observational, with no added
   master command, slave access, timing write or clear of bit 6.

An inverse is currently unjustified. Require a vendor field contract
or equivalent direct evidence of both edge effects, including whether
the first identical store is required. Establish the relevant hardware
request sources and a supported bounded condition covering the powered
forward and inverse windows. Stable full-word reads or a clean vendor
API shutdown alone leave this gate open. With that evidence, consider a
separate default-off profile with fixed forward/inverse bounds and
reserved recovery time. At the verified ADC endpoint `16100003`,
admit only `2900e408 → 2900e448 → 2900e408`, with double full-word
readback and exact context on both sides of each store. Restore master
before ADC, keep pending through RF-off and final health, and quarantine
uncertainty without replay. The new phase would add only the two ANA+0x18
stores and would preserve the qualified profile predicates.

## RFPLL continuation from local evidence

The archive relocation manifest and the linked worker guard
disassembly agree on the sequence following master init. PWDET and
FE init come first, followed by temperature and TX power background
setup, RC programming and local RC calibration, then filter DCAP.
The caller then reads host 1 slave `0x62` reg 15 and saves the byte in
PHY parameter storage at +398. It calls `phy_i2c_init1`, which
includes a series of host 1 slave `0x6b` writes, then
`phy_rfpll_chgp_cal`. The direct vendor trace physically brackets
these calls with RF power retained. The local RC calibration and
pre-calibration reg 15 read are linked evidence between wrappers.
See [vendor sequence](NATIVE-WIFI-VENDOR-SEQUENCE-20261129.md) and
[reference stages](../../experiments/s31-native-radio/vendor-phy-oracle-rfpll/reference-stages.txt).

The ECO0 charge-pump routine uses host 1 slave `0x62`. It clears
reg 15 bit 6, pulses bit 5, and checks reg 14 bit 7 after 20 µs
delays for up to 100 iterations. It reads reg 14[4:0], sets reg 15
bit 6, programs reg 15[4:0] from the measured code using saturated
`9 + floor(7 * code / 6)`, then reads reg 15 back into the same
parameter slot. The exhausted-poll path prints a diagnostic and
continues to code handling. Record the actual poll result and find
an independent RFPLL lock criterion before using this stage as a
readiness gate. The observed final latch `00730f62` is a reg 15
read result. It supplies neither the reg 14 completion history nor
lock evidence.

The next linked call, `phy_i2c_master_cmd_mem_init`, encodes and
fills command memory after charge-pump calibration. SAR2 conditional
setup, FE update, XTAL duty init and hardware channel-frequency init
follow. The ordering identifies additional hardware-master audit
targets and leaves bit 6 semantics unresolved. None of these later
stages have been qualified for native passive RX.

## Physical lifecycle follow-up

Orion s31-phy-oracle-master-lifecycle-20261130, pinned SDK 08e0d30a74ad0bfd5a34933142b80f45619ee410, ECO0. Added passive double snapshots of ANA and gated FE at all 13 synchronous PHY call boundaries and both existing power-hook pairs. No added master bit write or slave command in the observer; previously qualified PBUS/timing reference inverses remain in the base app. All reference markers PASS, FINAL_STATUS=0, full original flash and Linux restored, UART free.

ANA+18: first power-hook entry and return 2100e408, PBUS return through ADC return 2900e408, master-init return through RFPLL return 2900e448. Second power-hook entry RF=0 and return RF=ffff0000 both 2100e448. Thus bit6 remains set across at least one RF-off interval and subsequent RF-on transition in the official flow. All five public API boundary observations unavailable (ANA clock gate off); cannot assert final deinit clears or retains bit. At master-init entry/return, both passes show ANA CTRL0/1=01630466/005b0063, +08/+0c=07000000/07000000, +10=0, +14=40000001, selector=00ffff7f, route=0003fa04, timing=84/84/84. FE 1c/28/448/884/88c/890=80040000/00000000/16100003/5ffb400c/3ff87fff/00800a50. RFPLL stage entry/return retains CONF0=2900e448 and same FE words. No independent lock signal or internal request trace. The capture does not establish a safe live inverse.

A useful alternative is a dedicated reset-terminated initialization experiment, not a live inverse. Preserve the qualified reusable ADC profile; do not make a speculative clear of bit6. Evaluate actual reset coverage and independently verify original baseline after board reset. Do not equate ordinary RF power-off with controller reset. This remains a proposed experiment, not native qualification. Existing frequency inhibit and software ownership are necessary but not a proof of universal HW request exclusion.

SHA256 ELF c03155c589341942b29c9fda371273c74f4edb9523ac38b640bbbc039de3e4b9; app 7c1495033cd672e4d108078a28f6fd7be6d9edbcb8651ab8cf68d9cf59cca3bd; source 83ebcd7b3328014b04d22bd8203597f996ae358558be8f203a3ca287280d803d; parser 8727ed8c1aac3878caa604e95120999df9edb07bba1ad8be562803e58ebb46f0; session 9a94aa0b61eef80db2476900777f0a5fe6284f49983edce7b5b6d784a335f546; UART f4942189c299fb98e4dfeacf9201892136708a79eb2e811c09f688ff6f9309f5; parser log ea9873a10d645acf5c7fd603d267653b7cff0fdbda83d4af46ea24c4c019233b; restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c; runtime aeeaa23e032bb2deb31f2d4c3ed96f744296f37c4c4f65fb4039094b7ad68d84.

## Paired physical reset qualification

Orion s31-phy-oracle-master-reset-pair-20261130. Same official reference image, no reflash between four boots. Each boot produced fresh double samples at the first RF-off power-hook entry (2100e408) and second RF-off power-hook entry (2100e448). A bounded 2 s hold at the latter, before the original second power call, allowed host RTS assertion for 100 ms, followed by a new boot. Four observed POWERON reset causes, SDK reason 1; elapsed from host reset start through held marker 861/863/865/864 ms. Three consecutive set-to-baseline transitions passed. This proves recovery to the first official hook through the complete reset/boot path, not the isolated internal reset edge. The hold is a bounded task-level stall, not a deliberately hung bus or proof of recovery from every MMIO lockup. No new analog write in observer, no live clear of bit 6. Full original 16 MiB digest, Linux SMP/USB/Ethernet recovery and UART release passed; FINAL_STATUS=0.

SHA256 ELF 9c034175057cd5eee965209ad3655b559a8fadf7e17285393d28b3f29fa5bca6; app 0442fab17ee036d03c11557d0652d81c901bf49bb7218fd6c6a9050b14f43b04; source c0424b8e8aa6fc7c60d1d98d1d1b9171308dbfc1225de023e0d547b0141be835; capture aec03a20e154222e33f4a3f1115e9496bcdd34d4d387851d36cb58afe944bfc9; session e27bafa8d6daa01819ee918fbbdf975fdbe192900e9b65f69744ef87bd763ebf; UART 86dd45c7f55d1fd13d6c906dad06a8c1d7287b005768de5f943803185079b890; capture log 2cf90984f2fcf1f425159872646f7ecf1787f93afc5351894d71a9c08deb2c51; restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c; restored runtime 1e108676cf0616cc786b195e804da4203b9e952e017e343188a4c83dedca342d.

Separate Linux PREPARED reset observer experiment did not qualify: Orion s31-ana-reset-preflight-20261130, PREPARED fault prefix=7 attempted=18 verified=18 before baseline marker, and old harness rejected rv32imafc ISA. Root cause not isolated; do not infer reset failure. Candidate restored successfully, FINAL_STATUS=1; session 3c42b96c7a2aa246ffd789b7eaa86c298f454824055efa02a2fee04f65651e99, preflight-1.log 8d706bdf531a87d5a459bb54d841000dff5bc32688f67ab8582cd32adfafb14b. Unqualified observer changes archived in dedicated stashes and patches under runtime-worker-master-terminal-21, not merged. Keep previously qualified ADC base. Next experiment: guarded forward-only terminal initialization with reset recovery, independent host timeout and no release/replay after terminal store. Do not claim universal hardware exclusion or production readiness.
