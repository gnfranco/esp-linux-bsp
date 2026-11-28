# Native Wi-Fi IRQ group model and CLIC allocation checkpoint (2026-11-28)

Continuation of NATIVE-WIFI-IRQ-BROKER-20261128.md.
Experimental Linux branch experiment/s31-native-wifi-irq-broker.
Base 4d15bbaac9ec2e9f24c04eae9410931ed46a3bdb.
Group model 4ebc6e6bef00e6914f541e0a6b2cb87877fe2d2c.
IRQ-chip patch 286bbe53d119b6ce0a0c8bdee2b3ff4e83961b3c.

## Group model

drivers/soc/esp32s31-wifi-irq-state.h is a pure, not-yet-wired
protocol. States DISABLED, ARMED, PENDING, IN_FLIGHT, FAULT.
One externally serialized owner; MAC/PWR bit coalescing; epoch
and sequence identify a claimed batch. A stale completion cannot
change state. Unconfirmed drain faults; observed events while
in flight require a new batch. Overflow faults, and restart requires
external quiescence. The boolean proof inputs are not substitutes
for actual hardware mask, ACK/deassertion, synchronization or DMA
quiescence. No kernel lock, IRQ operation, userspace interface or
vendor callback is implemented by this header. Observed bits do not
prove events arriving while masked will be retained by hardware.

Reproduce host tests from this BSP checkout:
```sh
experiments/s31-native-radio/test-wifi-irq-group-model.sh \
 "$HOME/projects/linux-s31" "$HOME/deps/s31-research/wifi-first-20261127/irq-group-model-new"
```
Normal and ASan/UBSan tests passed, including 2000 observations
from two threads serialized by a host mutex, stale/duplicate tokens,
invalid source, stop/restart, unconfirmed drain and counter overflow.
Marker S31_WIFI_IRQ_GROUP_MODEL_PASS. The actual header also
cross-compiled with prepared kernel headers into an RV32 object
using a small test translation unit (not a kernel runtime test).
Header SHA256 6dce37a69e850643d88234f8652e3c7bb7fb932ee94ddcdf9e261b97ddde877e.
Private irq-group-model-01.log and irq-group-model-01 directory.
No KUnit execution or IRQ delivery tested.

## CLIC / INTMTX candidate

Codex GPT-6.2-Astra medium wrote patch, timed out (124) before
final review. Supervisor independently inspected and compiled
both objects. Ordinary INTMTX allocation reserves a slot without
routing; parent CLIC masks Self/Other IE, reads back both, orders
MMIO and installs chained handler, then repeats mask/readback.
Only successful parent setup allows the INTMTX route write.
Ordinary free disconnects route with readback flush; parent free
attempts both-bank masking; domain mutex is relied on for reuse
ordering. Per-CPU allocation/enable/disable logic unchanged.
The old ordinary allocation pending-clear write was removed;
pending/level behavior needs regression testing.

Both RV32 objects cross-compiled with saved Kbuild flags and
-Werror against prepared headers; checkpatch zero errors/warnings.
Marker S31_IRQ_MASK_OBJECTS_PASS. No full kernel link.
Private codex-irq-mask-01/agent.log, irq-mask-repro-01/compile.log.
CLIC SHA256 f6ff01ccc19faa6250c54cf4c226606e2a52fc09cd36bf95e7fb1bb604816f8d.
INTMTX SHA256 f8f80ea8b0e8b5d4023c616176e70778557d19d4421b579cef0ba2bd5e038ab4.

## Remaining safety gates

Do not flash this revision or enable Wi-Fi DT node yet. Initial
firmware route disconnection, physical two-bank mask semantics,
pending behavior, affinity transitions, and slot reuse are not
hardware-qualified. Free readback currently flushes but does not
validate route zero; mask failure on free warns, not quarantines.
Audit failure quarantine and shared per-CPU pool implications
before bench use. No claim of complete fail-closed hardware.
Fresh Kbuild still blocked by missing flex in container. Fix
toolchain prerequisites; compile full candidate and regress
SMP timers/IPI, Ethernet, USB, CAN and other IRQ peripherals with
verified rollback before enabling Wi-Fi resources. Keep grouped
dispatch and peripheral ACK path blocked pending these gates.
No flash, RF, vendor execution, or upstream PR in this checkpoint.
