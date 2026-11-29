# S31 persistent PHY calibration lease model (2026-11-29 UTC)

Continuation of NATIVE-WIFI-PHY-INITIALIZER-20261129.md.
Kernel experiment/s31-native-wifi-irq-broker
a2f40f15ea6c09eeaeb1ee750954794663472210.
BSP physical initializer proof remains d5e0010.

## Scope

Pure C state machine, no physical backend and no change to the
existing boot-only radio clock experiment. One zero-initialized
boot-lifetime lease, one exclusive generation-scoped owner, one
outstanding vendor call ticket. Caller must serialize operations,
authenticate owner tokens, prohibit callback reentry and pin
the backend independently of owner lifetime. External firmware
and other Linux driver exclusion are backend obligations.

Ordered seven-stage prerequisite chain:
radio grant (including shared analog/SAR exclusion), ICG maps,
ACTIVE selector, modem PLL source, Wi-Fi APB/BB, FE gates,
shared calibration clocks. Journal before possible side effects.
Clean -EAGAIN only when the stage is known not to have changed
anything; unwind the verified prefix after positive quiet proof.
Other acquisition errors may mean partial side effects and
quarantine the possible prefix. Drop checks ownership/drift
and confirms restoration, reverse order, stop at first doubt.
Activation requires a positive verification of the full grant
and prerequisites. Release requires no outstanding call and
positive RF quiescence stable through teardown. Known busy
returns -EBUSY, unknown quiet quarantines. Generation and ticket
wrap rejected; stale tokens cannot release a current owner.
Owner death quarantines, including before activation. Explicit
failed-call API for an uncertain vendor invocation retains the
ticket and all possible prerequisites; no further access.
No RF-quiescence claim from clock readback or function return.

## Code and validation

drivers/soc/esp32s31-wifi-cal-lease.h SHA256
bbf1697a1861a218c721551988788f77d3f26b7ffc2784d4a00cf139cd50d608.
tools/testing/selftests/esp32s31/cal-lease.c SHA256
0d4f2305edf656fdbc3a7b24501049c3d4a268fc84ea88da3f12c170d5215b17.
Selftest Makefile integrates cal-lease alongside clock-lease.
Codex CLI 0.172.0, gpt-6.2-astra medium, timeout300, exit0,
28,294 tokens reported in agent log (not remaining quota).
Codex implemented model and stage-by-stage fault-injection tests.
Supervisor added explicit uncertain-call transition and tests.

Normal and ASan/UBSan tests passed independently outside sandbox,
both old ICG and new calibration lease. Codex sandbox initially
reported sanitizer runtime ordering; rerun passed with leak
detection disabled under ptrace. Supervisor standalone sanitized
executables passed. Strict checkpatch 0 errors/warnings/checks
with generic FILE_PATH_CHANGES advisory ignored.
RV32IMAFC ilp32f static cross-link PASS using 14.1.1 toolchain;
ELF32 RISC-V single-float ABI. Binary SHA256
d9c90f25fa7e77919d635928bd89d6407c0836fd5e6e34271f8a3374c9847c4c.
Private codex-phy-persistent-01/supervisor-final.
No physical execution of this selftest, no flash writes,
no hardware changes, no vendor call, no upstream PR.

## Next critical gate

Implement persistent kernel backend, not a raw MMIO API:
refactor the qualified nested clock bench into explicit stage
acquire/verify/drop with lifetime-owned resources and lock
serialization. BB reset is not reversible; keep its actual
ownership and failure rules. Analog I2C controller sharing,
RF quiescence proof and stable teardown are not supplied by
this model. No user mapping, suspend/resume, unbind, owner-death
recovery, DMA, interrupt delivery or calibration is qualified
by the model alone. Do not start vendor calibration until
backend ownership, critical callbacks, RF shutdown and
controlled physical access are established.
