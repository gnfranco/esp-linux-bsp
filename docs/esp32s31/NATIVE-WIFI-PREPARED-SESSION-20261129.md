# S31 PREPARED-only session transition layer (2026-11-29 UTC)

Continuation of NATIVE-WIFI-PREPARED-BENCH-20261129.md.
Kernel 3d3b5671d7901a2a19da925a8fab88dc5c703067 on
experiment/s31-native-wifi-irq-broker.

## Scope

Introduce s31_prepared_session with a stable-object owner token and
internal lease handle. Separate start, verification and stop from the
existing 50 ms boot-only physical dwell. Require PREPARED, a full prefix,
no vendor calls and successful verification before release. On unexpected
owner loss, latch quarantine without additional writes. Reject duplicate
acquire, stale generation and operations in quarantine.
The caller still owns serialization and lifetime of the context and claims.
No DT change, no userspace API, no vendor activation, no analog access or RF.
The current driver still uses the stack and devm claims; this patch
deliberately does not enable a hardware lease beyond probe.

## Review and validation

Codex CLI 0.172.0 gpt-6.2-astra medium, read-only review, exit 0.
Review identified boot-state check, stack context, devres lifetime after
probe error/unbind, lack of independent radio/SAR/analog grant and
insufficient general RF quiescence proof as enablement blockers.
The session wrapper and tests were implemented and supervised separately.
Offline selftests clock-lease, cal-lease and prepared passed with
host GCC -std=c11 -O2 -Wall -Wextra -Werror.
The existing prepared journal checks cover 35 write failures plus
35 readback-drift injections; new session entry points repeat all 70
with quarantine and no subsequent writes. New lifecycle checks include
duplicate start, verification without writes, two simulated observations,
one reset pulse, exact baseline restoration, stale generation,
owner loss and verification failure. These are models, not process,
suspend, detach or physical runtime tests.
All tests also passed with ASan/UBSan, -O1 -g -fno-omit-frame-pointer -no-pie.
Strict checkpatch: 0 errors, 0 warnings, 0 checks; git diff --check clean.
Incremental xipImage and dtbs build exit 0, same qualified existing
wifi-reserve-kbuild-01 config and riscv64-esp-linux-musl GCC 14.1.1.
Private prepared-session-01/build.log.
xipImage SHA256 2eb2fe1f51bc4779c7b80665ab50a7538218e9fb7867202083348064630a6bc5.
No new board flash, no runtime or RF regression claimed.
Orion UART detected; Codex installed and run on linvora-dev.

## Next gate: resource owner independent of driver binding

Keep the existing bench and default path unchanged. Establish a
boot-lifetime resource owner for the opt-in experiment, including
journal/backend storage, MMIO region claims, IRQ actions and their
callback data, provider/power lifetime and kernel code.
A device reference or suppress_bind_attrs alone is insufficient:
platform remove is void and devres is released after removal or failed
probe. Prove fail-before-acquire, clean detach, retained claims in
quarantine and refusal of reprobe. Then separate boot admission from
runtime verification, enforce PM exclusion and independently establish
exclusive radio/SAR/analog ownership and no-vendor quiescence through
release. Only after these gates, add a separate default-off physical
PREPARED hold across userspace; still no RF or vendor activation.
