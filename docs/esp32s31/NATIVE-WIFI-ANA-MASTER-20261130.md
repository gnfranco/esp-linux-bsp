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
