# Native Wi-Fi single-worker task lifecycle prototype (2026-11-28)

Continues NATIVE-WIFI-FIRST-TASK-20261128.md and
NATIVE-WIFI-TASK-TEARDOWN-20261128.md.

## Implemented scope

Five OSI v9 callbacks: task_create, task_create_pinned_to_core,
task_delete, task_get_current_task, task_get_max_priority.
One controller and one joinable Linux pthread worker. Explicit
configuration for maximum priority and two logical CPU IDs; actual
pthread affinity is applied before entry when requested. Core IDs
outside the two-core range are treated as unpinned, as in the pinned
S31 adapter. Explicit 1 MiB request cap, stack rounded up to Linux
minimum and a 4 KiB multiple; this is a prototype policy, not a
qualification of vendor task stack requirements.

Worker startup publishes the opaque handle before invoking entry.
Generation changes across reuse. Worker cancellation disabled.
Self deletion uses pthread_exit and an exit cleanup handler; ordinary
return also reaches that handler. Controller-side quiescence checks
join the exiting thread, including TLS teardown, before reuse.
Live remote deletion aborts rather than returning to the vendor
fallback that immediately frees the queue. An exiting worker may
be joined by the controller; no forced deletion or pthread_cancel.
Controller cancellation must remain disabled during operations.
A join can block in TLS teardown; use an outer watchdog. This module
is single-worker and thread-context-only, not a complete RTOS
scheduler, ISR-safe service or proof of vendor shutdown ordering.
The max-priority value is configuration metadata only; no FreeRTOS
priority scheduling is implemented. No vendor publication permitted.
Exact FreeRTOS stack/return-code semantics and actual S31 task
configuration remain to be confirmed from pinned sources.

## Validation

Codex GPT-6.2-Sol medium timed out (124) without code changes.
Supervisor implemented the prototype directly. No independent
second-agent review completed.

New static teardown audit passed on pinned runtime; execution_allowed=false.
Standalone normal host and ASan/UBSan with leak detection passed:
creation, publication/identity, affinity, rejection of invalid stack
and priority, single-worker bound, natural return, self deletion,
generation reuse and fatal rejection of live remote deletion.
Combined unpublished v9 table has 43 non-null fields, 83 null.
Synthetic worker uses real combined queue and per-thread semaphore
callbacks, then self deletes; controller joins before queue deletion.
Normal and ASan/UBSan combined tests passed. Six static RV32 ILP32F
ELFs compiled with exact ISA attributes; none executed on target.
No vendor ppTask execution, flash change, hardware or RF scan.

Reproduction:
```sh
d="$HOME/deps/s31-research/wifi-first-20261127"
experiments/s31-native-radio/resources/build-radio-osi-services.sh \
 "$HOME/deps/s31-research/radio-demand-20261127" \
 "$HOME/toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-" \
 "$d/osi-services-repro-new"
```

Private evidence: osi-services-repro-05 and osi-services-repro-05.log.
Marker S31_WIFI_OSI_SERVICES_REPRO_PASS.
Manifest SHA-256 e822ab69c04c04e1c80b4a4ca2bc4bafc3c8e25746666dd7b9234bb79022ff2a.
Integrated RV32 SHA-256 60b7d3d5542f8f770a6598dfe98fabf5c8d2c72c8b6e1cd039bc51d8a5eef93e.
Task RV32 SHA-256 67c1bfcb604ba3563520a05db6097ce40398d852ba883fed8ff03c3231fab41c.
Inventory SHA-256 40770c9431c2a0ba4b31d70a4f066e73f05e8241ce59eb491de426505c12e34a.

## Next gate

Review task semantics and scheduler/stack/affinity assumptions from
pinned official source; target-run synthetic OSI tests on qualified
F-only image with verified rollback. Wire the real logging callbacks
with their thread/ISR context restrictions. Then implement real
IRQ/spinlock semantics and narrow PHY/clock/reset resource broker
with ROM/MMU/DMA ownership and explicit teardown. Do not invoke
vendor ppTask before its required runtime and resource contracts hold.

Container cgroup at checkpoint: CPU quota 100000/100000 (one CPU),
memory.max 1073741824 (1 GiB). Host resources are not container limits.
