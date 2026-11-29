# S31 restricted runtime admission audit

Continuation of NATIVE-WIFI-PREPARED-RUNTIME-AUDIT-20261129.md.
Kernel b1fee50230813c4ee000db2fa66318beeb50b7bd unchanged.

## Reproducible offline audit

New experiments/s31-native-radio/wifi-runtime-grant-audit.py checks
SHA256 manifests, file SHA256 and Git blob identities for 17 pinned SDK
files across PMU, LP clock/reset and analog I2C register sources. It
checks required register offsets and field positions; parses the kernel
configuration and the archived runtime observations. It detects
inconsistent raw versus decoded fields, missing evidence and config/log
mismatch. It reports no runtime grant even if the config passes and
both force-stall/ack flags are present: observations alone do not prove
a durable hardware grant. It is not a hardware interface or authorization.
The companion negative test passes 10/10 malformed or inconsistent
evidence cases using the archived observation and its original config.

Reproduce from the BSP worktree on linvora-dev:

    base=$HOME/deps/s31-research/wifi-first-20261127
    python3 experiments/s31-native-radio/wifi-runtime-grant-audit.py --sources "$base" --config "$base/prepared-restricted-01/original.config" --log "$base/prepared-runtime-audit-01/evidence-summary/owner.log"
    python3 experiments/s31-native-radio/wifi-runtime-grant-audit.py --sources "$base" --config "$base/prepared-runtime-audit-01/restricted-kconfig/.config"
    python3 -B experiments/s31-native-radio/test-wifi-runtime-grant-audit.py "$base/prepared-restricted-01/original.config" "$base/prepared-runtime-audit-01/evidence-summary/owner.log"

The original profile is blocked by DEVMEM and DEBUG_FS. The archived
physical sample has WAITI_RDY=1, wake enables=0, STALL_RDY=0 and
FORCE_STALL=0. Restricted Kconfig passes; there is not yet a runtime
sample from that configuration. Logs retained in prepared-restricted-01.

## Source findings and next physical gate

Pinned PMU LP_CPU_PWR0 (+0x1ac): WAITI_RDY bit0 RO, STALL_RDY bit1 RO,
FORCE_STALL bit18 RW. LP_CPU_PWR1 (+0x1b0): SLEEP_REQ bit31 WT.
LP_CPU_PWR2 (+0x1b4): wake enable register.
LP_PERICLKRST CPU_CTRL (+0x4) bit30 is clock force-on, not clock
telemetry; bit31 is a write-trigger reset, not a held reset control.

Orion local ESP-IDF commit 08e0d30a74ad0bfd5a34933142b80f45619ee410
components/ulp/lp_core/lp_core.c: ulp_lp_core_stop disables wake sources
and requests LP sleep. components/hal/esp32s31/include/hal/lp_core_ll.h
shows the actual sleep request and wakeup register accesses.
No documented force-stall acknowledgement/release sequence was found in
the inspected SDK HAL/ULP implementations. Do not write a guessed
force-stall or reset sequence; WAITI is not proof of durable exclusion.

Pinned modem analog master registers: two software master BUSY bits,
burst-error flags and hardware arbiter-disable bit. The SDK
regi2c_impl.c selects a slave and waits for master BUSY to clear;
neither an instantaneous idle sample nor the arbiter-enable state
proves exclusion of autonomous masters. Do not disable the arbiter.
A future diagnostic should separately qualify read-only observations
of the analog controller and SAR, then establish actual shared ownership
and a documented quiescence/release contract before extending the hold.

Codex CLI gpt-6.2-astra medium read-only review attempted with a 150s
limit; exit 124, no completed conclusion. Findings above independently
derived from pinned headers and the local SDK source.

## Restricted build

Reusing existing wifi-reserve-kbuild-01, preserving original.config and
audit-tested-xipImage in prepared-restricted-01. The restricted profile
was copied from the verified olddefconfig output. Its full configuration
change triggers broad recompilation. Build command -j3, container CPU
quota observed 100000/100000 (one CPU equivalent), process 63909.
Build log prepared-restricted-01/build.log. At this checkpoint build
is in progress; no completed image hash, new flash or physical result
claimed. Verify process exit and final config, size and image hash
before transferring to Orion. Next: use the previously verified rollback
procedure, test absence of /dev/mem, repeat the read-only owner audit and
PM veto/detach, verify SMP and restore original five slots. No runtime
clock extension, vendor call or RF calibration authorized by this audit.
