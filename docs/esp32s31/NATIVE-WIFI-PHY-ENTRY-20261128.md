# S31 native PHY entry and shutdown offline audit

Continuation of NATIVE-WIFI-ANA-I2C-20261128.md; kernel
803a423770da9b5ad34ce91cb15e10d126e85b55 unchanged.
Codex CLI 0.172.0, gpt-6.2-astra medium, bounded 160 seconds,
status 124. Codex produced the initial audit script; supervisor
ran it and added explicit ELF, symbol count, ROM map integrity
and weak critical callback checks. No target execution.

## ABI and closure

Pinned libphy.a SHA256
116c7c3a55e2ddfd7937edad2667b5d64717f1967519a0201ca6354246f0b1a2.
Pinned esp_phy_init.h SHA256
c872f340de7a88f306d8bca90697b03f86834c956ab13b1b3893294e12cf95f9.
Official private phy.h fetched at ESP-IDF
fff9895c82d744c7237be8847347bdd1b07c6643, Git blob
dcbafcab29643bcd3654e0de347bc3e4c768434d, SHA256
8c6ebdc8cf88b1d05dfd85c53c291a89a0d0b16b0cd90db9cc1eadfc08add4fd.
Kept privately at codex-phy-entry-02/supervisor/components/esp_phy/
include/esp_private/phy.h. Declares int register_chipv7_phy
(const esp_phy_init_data_t *, esp_phy_calibration_data_t *,
esp_phy_calibration_mode_t). ESP_CAL_DATA_CHECK_FAIL=1; other
return values reserved by header. Do not equate return zero with
proof of physical RF operation. S31 init data 128 bytes,
cal data 1904 bytes (version 4, MAC 6, opaque 1894); full mode 2.
Sizes derived from pinned definitions; actual alignment/access
and storage ownership still need qualification. IDF storage path
fills factory STA MAC and uses valid data/version/checksum; initial
full-cal path allocates zeroed calibration data. No NVS writes.

Independent supervisor link roots register_chipv7_phy, phy_close_rf,
phy_wait_freq_hw_hop_done, get_phy_version_str: 146 external
symbol names, 143 direct ROM matches, 3 unmapped
(phy_printf, rtc_clk_xtal_freq_get, sprintf). Private closure
SHA256 e62a60970c29473554ea709030bdf8d88e954f50b270d16fc5876b48d812c7a1.

Final reproducible Codex-derived audit selects register_chipv7_phy,
phy_close_rf, phy_xpd_tsens and phy_wait_freq_hw_hop_done.
GNU ld -r --gc-sections --no-relax; ELF32 RISC-V single-float ABI.
144 undefined symbol names, 142 direct ROM map matches, two
unmapped: phy_printf and rtc_clk_xtal_freq_get. Counts differ
because roots differ, not because dependencies were implemented.
Some names may remain in symbol table without retained relocations;
not a proven executable closure. No fake stubs, no executable
linked against ROM addresses. Both phy_i2c_enter_critical and
phy_i2c_exit_critical weak definitions are two-byte ret instructions,
confirmed by nm and objdump. They cannot provide synchronization.
Hop completion helper and its callee require semantic verification;
do not infer quiescence from function name. ROM data and function
addresses require separate actual mapping, permissions and ABI
proof. SDK printf source provides real variadic logging;
crystal rate must come from qualified hardware/clock contract.

Run:
python3 experiments/s31-native-radio/wifi-phy-entry-audit.py --private-output-parent "$HOME/deps/s31-research/wifi-first-20261127/codex-phy-entry-02"

Final PASS; SHA256 of private phy-entry.o
2e754023fa59484bee7a2bbfd168bbba37e0cd05770f6312d027d3a898e93e5b.
Private audit-final.log and generated s31-phy-entry-* directories.
ROM manifest SHA256
ee1ac73f713526b2a5ac051d1f074b8a3f6a4ef39dd6a1755d1a5d8956a5659d;
all listed Git blob IDs verified. No vendor binary or source
published. No upstream PR. EXECUTION_ALLOWED=false.

## Remaining work

Implement actual PHY logging, crystal frequency provider, critical
callbacks and scope/ownership contract; qualify ROM executable/data
access and ROM function table initialization, shutdown completion,
calibration memory and MAC policy before any vendor invocation.
Current physical evidence is the earlier fixed BBPLL status read,
not RF calibration. No hardware changes in this increment.

## Linux PHY service prototype, 2026-11-29

The standalone adapter and tests live in
`experiments/s31-native-radio/resources/radio-phy-service.{c,h}` and
`test-radio-phy-service.c`. All calls require ordinary process thread
context with cancellation disabled. The prototype has no vendor entry
point, hardware access, or production clock observation provider.

* **Logging.** The pinned `esp_phy/src/lib_printf.c` confirms the variadic
  signature and integer length result. This adapter passes the original
  format and arguments to `vfprintf` under the stderr stream lock, flushes
  under that lock, then returns the byte count. Formatting or output failure
  returns the negative libc result. A flush failure after a successful write
  returns -1. A null format returns -1 with EINVAL. A failed call can have
  emitted a prefix. Serialization covers one call among stdio users of the
  same stream. The older standalone `wifi-userspace-log.c` link proof has
  its own `phy_printf` definition and belongs to a separate build.
* **Clock.** Supply an independently qualified board crystal observation in
  Hz to `radio_phy_clock_init`. Only 40000000 is accepted. One caller can
  publish it per process. Failed initialization returns false and leaves the
  stored value intact. Before publication the getter aborts because its ABI
  has no documented error value. Afterwards it returns 40 MHz. The S31
  `rtc.h` and `rtc_clk.c` declare an enum return. The pinned
  `soc/clk_tree_defs.h` defines its value as 40, and `clk_tree_ll.h` reads
  the MHz field in LP_CLKRST. The test compiles a compatible redeclaration
  and checks the enum value and width against the actual RV32 compiler.
  The initializer trusts its caller to identify the clock and qualify the
  observation. A 40 MHz device-tree property alone is configuration, not
  physical proof. Host tests inject a synthetic rate.
* **Critical sections.** The SDK defines `uint32_t phy_enter_critical(void)`
  and `void phy_exit_critical(uint32_t level)` in `phy_init.c`. Entry
  selects an ISR or task primitive and returns zero. Exit ignores the level.
  The separate weak `phy_i2c_*` hooks in the entry audit lack a verified C
  prototype or nesting contract. The internal `radio_phy_critical_enter`
  and `radio_phy_critical_exit` therefore model one exclusive acquisition
  at a time per owner. Other threads wait. A process-private robust
  error-checking mutex lives for the process lifetime. Recursive entry,
  unmatched or foreign exit, and detection of an abandoned lock abort the
  process. Callers must exit before thread termination. This models Linux
  thread ownership only. ISR exclusion, coordination with kernel drivers,
  physical MMIO ownership and vendor execution remain unqualified.

From the repository root, use the local ESP-IDF source cache at the revision
above and a fresh output directory. The script verifies Git blob IDs before
using SDK evidence. It runs native tests normally and with ASan/UBSan
(leak detection disabled), then statically links the RV32 test and checks its
ELF class, machine and single-float ABI. Only host binaries execute.

```sh
experiments/s31-native-radio/resources/build-radio-phy-service.sh \
  "$HOME/deps/s31-research/wifi-first-20261127" \
  "$HOME/toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-" \
  output-phy-service-test
```
