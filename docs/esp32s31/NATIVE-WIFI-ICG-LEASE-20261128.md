# S31 Wi-Fi ICG transaction model (2026-11-28)

Continuation of NATIVE-WIFI-MODEM-PMU-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
39670719bc9437f4d3aeca8b8b778f40e3a0782f.
GPT-6.2-Astra medium via Codex wrote the header and host selftest;
the agent hit its 170s timeout (124) after the selftest passed.
Supervisor independently inspected and retested the final files.
No physical write, flash, RF, PHY, IRQ enable or driver integration.

## Policy and provenance

New private phy-icg-sources-06/sources.tsv contains four files
from ESP-IDF fff9895c82d744c7237be8847347bdd1b07c6643 with Git blob
and SHA256 verified; manifest SHA256
d9be9dbe99517cddf4478f184b4a4f36cfa8c4086d5f3bb250e0e8a324d88c2a.
pmu_types.h defines sleep=0, modem=1, active=2 as bitmap indices.
Prior pinned modem_clock_impl.c, modem_clock_hal.c, register and LL
headers define ICG state map fields and SDK default policy.
MODEM_SYSCON CLK_CONF_POWER_ST offset 0x0c:
MODEM_APB[31:28], MODEM_PERI[27:24], WIFI[23:20], FE[15:12].
Add ACTIVE|MODEM (6) for APB/WIFI/FE, ACTIVE (4) for PERI.
Whitelist additive bits 0x64606000. BT and ZB excluded.
MODEM_LPCON CLK_CONF_POWER_ST offset 0x20:
LP_APB[31:28], I2C_MST[27:24], COEX[23:20], WIFIPWR[19:16].
Add ACTIVE|MODEM for each: 0x66660000. This models state maps,
not gate registers. Never overwrite preexisting policy, reserved
bits or sleep bits. SDK all-domain initialization is broader;
this is intentionally a scoped experiment, not full PHY enable.

## Model

drivers/soc/esp32s31-wifi-clock-lease.h, SHA256
c6c5b6d15e22d796032c8a4137bb8e54c281d841d0da5b4349e6cc3c65201edd.
No MMIO backend or addresses. Caller must serialize all operations
and backend changes, hold unique live token and stable independent
grant across each call. Check baseline of both registers and reject
overlapping or unauthorized requests. Journal only newly added
bits before each update, verify full readback and resample both
registers before success. Roll back journal in reverse register
order after failure, including a potentially partial failed write.
A failed restore or detected collateral change leaves FAULT;
no reuse. On release, drift in a register prevents modifying it,
other owned register may be restored; no recovery API. Owner
stability and shared hardware writer exclusion remain assumptions,
not established by the model.

## Reproduction

In Linux tree:
make -C tools/testing/selftests/esp32s31 OUTPUT=/absolute/existing/dir run_tests
Host selftest passed; separate ASan/UBSan build of clock-lease.c
passed. Supervisor also ran independent ten-case test, normal and
ASan/UBSan. Cases include baseline mismatch, non-whitelisted
bits, overlap, preexisting bits, read failures, partial write
failure, dropped write, reverse restore order, collateral changes,
wrong owner, lost grant, restore failure and permanent fault.
Private codex-clock-lease-01/repro/kselftest.log SHA256
dc9347a0917c3768dbc602bf41e8cfb7af6101aac7fbd3f146dcb2c543b8dd21.
Selftest source SHA256
cd438c419dc057181b68f363b20f9a8d87dae52623b1aa00bad0a9e041dab866.
Checkpatch zero errors/warnings on header and C test.
Cross-compiled small translation unit using prepared kernel
Kbuild RV32 flags -Werror, kernel-model.o SHA256
1d8847403b4d4015eb104b4bd61b742db52c04a21ad68f45c63766117d8ec71d.
No full kernel link, no execution on S31, no top-level selftest
registration yet (invoke directory explicitly).

## Next gate

Qualify actual PMU ICG selection and stable ownership, then
integrate narrow regmap-backed ICG-only experiment with both
physical IRQs still masked. Read/verify/restore exact baseline,
test shared users and fix the sysfs device-name mismatch.
Do not enable clocks, PLL, reset or PHY based solely on model PASS.
No upstream PR.
