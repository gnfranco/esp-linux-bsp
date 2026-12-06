# D68-C — physically receiving ESP-IDF differential reference (2026-12-06)

D68 Linux baseline: `a590439de8f98ef2b1bdb1f4ecec67290112f423`.
BSP baseline: `2cce00ea759933059243c78ea6f26a9a8609b9da`.
This is a separately flashed experimental oracle, not the native Linux Wi-Fi
implementation. It never associates, actively scans, sends a probe request,
or calls a deliberate transmit API. Official PHY calibration may emit RF;
the independent beacon witness is not a measurement of RF silence.

## Reproducible reference

- Source: `d68-c/reference-app`; read-only diagnostic MMIO, 17 fixed official
  S31 symbols verified at compile time. No analog/PLL programming or tracking
  calls from the app. A failed live power/clock guard stops diagnostic reads,
  not the official SDK. Partial observations never qualify the full vector.
- ESP-IDF `08e0d30a74ad0bfd5a34933142b80f45619ee410` (6.2), submodules
  esp_phy `5695f4f38108658bc4a33e4712c1ebcb34911434`,
  esp_wifi `66c5b501748947811e5d6d33f4c70ab3e05944ff`,
  esp_coex `ddc56fa524a38df3098d2f36475fbe3eefe9b4f4`.
  All 15 matching S31 archive library/init-data files had identical hashes.
  No binary library, raw disassembly or network identity is committed.
- Official riscv32-esp-elf GCC 16.1.0 esp-16.1.0_20260609; compiler archive
  SHA256 `0b029ab31ebc7f74e2c4779077251b21a22cd620669dc4c82e7adc478d403a8d`.
  PHY lib SHA256 `37a56eb83a54cf4378c121ff131befbc10a4490347ffe36317d66d95483578e7`;
  init-data C SHA256 `0781df6354080084c220893715670df50a6753c6e4f434541342f349d7a728d6`.
- SDK checkout/toolchain/Python environment on Linvora-dev
  `~/d68-c-sdk`. Research and final evidence are private at
  `~/deps/s31-research/wifi-first-20261127/d68-c`.
  The project uses MINIMAL_BUILD; only the eight necessary pinned submodules
  were initialized. The internal IDF_SKIP_CHECK_SUBMODULES flag prevented
  unrelated target downloads. Build jobs limited to three.
- Generated sdkconfig SHA256
  `48c497246cc29865f5a35708895e19f935a005f6d18cfe0b8223ffb9e96c7fbb`.
  Wi-Fi NVS/calibration persistence, PHY init partition, system PM and BT
  disabled. RAM Wi-Fi storage; WIFI_MODE_NULL; passive management filter;
  channel 7, no secondary channel. PS set/readback NONE. HT20 bandwidth
  setter returned INVALID_ARG in NULL mode; readback = 1 (WIFI_BW20),
  channel readback and accepted packet metadata support 20 MHz.
- Qualified image ELF SHA256
  `6158d807e9e6b0c43ea2c35b7ff83d635ea40c647301309ab25369d11739be3c`;
  flash app SHA256
  `8b04d4905eeaa0af32046588ae7fcc629a1b2b886ca48d16a842e94a29d78bc3`.
  Firmware reports shortened ELF hash 6158d807e; S31 ECO0, 40 MHz XTAL,
  PHY version 100,dd4c590,Jul 14 2026,10:33:03.
- App size 0xa7150, 35% free of 1 MiB factory partition. Bootloader
  0x2000, partition table 0x8000, app 0x10000, DIO 80 MHz, 16 MiB flash.
  The original full-flash hash was checked before each write and after rollback.

## Three physical attempts

| Attempt | Management callbacks | Accepted beacon | External beacons | Outcome |
|---|---:|---:|---:|---|
| 01 | 2 | 0 | 1461 | strict presumed FCS relation rejected callbacks |
| 02 | 2 | 0 | 1454 | metadata showed sig_len=234, dump_len=238, state=0, channel=7, second=0 |
| 03 | 2 | 1 | 1491 | independently validated receiving reference |

The second attempt proved the presumed length ordering was wrong for this
S31 callback. Third attempt accepts either length convention within four
bytes, requires both lengths to cover the 36-byte fixed beacon header,
successful RX state, primary channel 7, no secondary channel, and checks
only the first frame-control octet (0x80). No address, SSID or payload is
logged. The first third-attempt callback had second=192 and was rejected.
The accepted callback had state=0, channel=7, second=0, sig_len=234,
dump_len=238, fc=128, reject_mask=00. The 200000 us counting window was
397082..597082 us, first/last beacon delivery 557341 us. No saturation.
The validator explicitly checks the bounded logged metadata and the
window, not just a firmware success flag. Fifteen synthetic cases pass.

All three attempts had 51/51 valid read-only data, unchanged across PRE,
POST_RX and POST_WINDOW. Third attempt samples:
394780..394816, 397064..397079, 604954..604968 us. Retained LOCK_UNKNOWN.
All raw v1 words in each phase:

```
19c00000/ffff0000/91580002/ffffffff/ffffffff/33330000/c0000000/00201002/64646400/0038e7ff/00000007/66660000/012f0669/00c2026b/2900e444/00fffff7/0003fa04
```

Actual independently validated markers: D68C_BEACON_RX_PASS count=1,
D68C_VECTOR_PASS LOCK_UNKNOWN, D68C_REFERENCE_PASS. Timing/channel/validity
all pass. Each candidate full flash digest passed both before and after the
run; no persistent flash changes. All three rolls restored the full
16 MiB digest `552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`
and original Linux runtime. All external monitor runs had zero kernel
drops. Final successful run FINAL_STATUS=0, UART_FREE, original managed
link preserved. External USB storage not tested by this experiment.

Private evidence archives (each 24 manifest files verified on Linvora):

- 01: `1459e95412f198db0213a0cf8dceec83cfb316ee8594748cb5e3a12f9cfb39fc`
- 02: `ec18f9aa4d875843f82f41c1d9e310e9e75ab7ffe0ab4df93d86df15d6fc04a4`
- 03: `75fca2c5d42f242baf3a12f9f305e3112fe9e702c4c676f642d80f1c33dd6f5c`

Full third candidate SHA256
`de7291abbdfbf49c74b641a616a3d89562179d9db0c8991800003b66eead2f2d`.
W510 private evidence under qualification-20261204/d68-c{,2,3}.
Deltas were independently reconstructed and verified on W510.

## Differential findings and D69 design

The receiving IDF vector is identical across stages, not equal to D68.
See `d68-c/compare-v1.tsv` (51 matched comparisons, no network identity).
Ten of 17 words differ. Significant decoded POST_RX differences:

| Register | Native D68 | IDF receiving | Interpretation |
|---|---|---|---|
| PMU_HP_ACTIVE_HP_CK_POWER | 5dc00000 | 19c00000 | MPLL and MPLL I2C bits 30/26 differ; Linux memory/clock policy must remain intact |
| PMU_CLK_STATE3 | ffff0000 | 33330000 | PMU digital PLL clock/power states, not RFPLL lock |
| MODEM_SYSCON_CLK_CONF | 10201002 | 00201002 | SEC_APB bit 28 on only in Linux |
| MODEM_SYSCON_CLK_CONF1 | 001be7ff | 0038e7ff | BT_APB/BTBB bits 16/17 in Linux; FE DAC bit 21 in IDF, deliberately disabled in Linux |
| MODEM_LPCON_CLK_CONF | 00000004 | 00000007 | WIFIPWR bit 0 and COEX bit 1 absent in Linux, ANA master bit 2 shared |

ANA controller words and config latches also differ. They are not a
license to replay transactions or copy entire registers. RF power,
XTAL/controller domain state, power-state maps and FE ADC gate agree.
Neither vector provides an RFPLL lock bit.

**D69 first isolated hypothesis: CLK_COEX_EN, bit 1 only**. In the exact
official S31 source, modem_clock_impl.c lists COEXIST in WIFI_CLOCK_DEPS
for PERIPH_WIFI_MODULE (unlike the PHY calibration-only Wi-Fi dependency
list); modem_clock_coex_configure calls modem_lpcon_ll_enable_coex_clock,
which sets clk_conf.clk_coex_en. Header defines bit 1 in LPCON CLK_CONF
at 0x2010f018. This is stronger source evidence for a functional Wi-Fi
clock dependency than simply matching calibration snapshots.
Source SHA256:
modem_clock_impl.c `bb7c9c6eed3fc1fad9bd8d951c2800dab03b8b4d643343ece9943403c5f1caa8`;
modem_lpcon_ll.h `5e6ce588f2e029aa3b895b57b0cfdad25efeacfc3cea835cdc320bcd06d5608f`.

D69 should require a default-off trial property and full D68/D67 profile,
exclusive runtime owner, qualified active clocks/power and deadline.
Audit the acquisition placement against the native worker and the SDK
dependency's lifecycle. Hold only COEX bit 1 for the bounded RX operation:
read/require 0x4, masked set to 0x6, verify no other bit changes, run the
unchanged channel-7 sniffer/DMA observation with the same independent RF
witness, disable RX before masked inverse to 0x4, verify readback and
all original guards/rollback. Validate failures at each step in the
worker host models and sanitizer suites; then rebuild XIP and qualify
physical safety separately from frame reception. A positive differential
is evidence to investigate, not proof by itself. A no-frame result with
safe inverse narrows the hypothesis; only then evaluate bit 0 WIFIPWR
independently, and whether clock lifecycle placement was sufficient.
Do not enable both bits at once. Do not copy IDF PMU/MPLL or DAC policy,
write analog latches, enable BT, transmit, or assume RFPLL lock.
No kernel changes or upstream PR in D68-C.
