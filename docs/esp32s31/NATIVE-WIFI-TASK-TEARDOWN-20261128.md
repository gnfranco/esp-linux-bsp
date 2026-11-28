# Native Wi-Fi task teardown: static evidence (2026-11-28)

Continuation of NATIVE-WIFI-FIRST-TASK-20261128.md. Exact pinned runtime
SHA-256 1a3a30b511390c1618dbff01cb147ac8e9fc11185230665e7c49240836658fac.
Pinned esp_adapter.c Git blob 48b2ba9dc31037f74b22917664423321a16af8d2.
Static inspection only; no vendor execution or hardware writes.

- pp_delete_task normally creates a semaphore, posts event 15 and
  waits indefinitely for the semaphore. If queue/task is missing,
  semaphore creation fails, or post fails, manual deletion is used.
- ppTask (.wifi0iram.7) gives the semaphore at e4/e6, then deletes
  the Wi-Fi queue at f4/f8, clears pp_task_hdl at fe and s_wifi_queue
  at 106, and calls _task_delete(NULL) at 10a..110. The semaphore
  acknowledgment therefore does not prove worker exit or cleanup.
- pp_delete_task_manually calls _task_delete(pp_task_hdl) at 18/1c,
  clears its handle at 1e, and deletes the Wi-Fi queue at 34/38.
  Returning successfully before actual task quiescence is unsafe.
  POSIX cancellation is not a substitute for FreeRTOS task deletion.
- Require an explicit worker-exit/cleanup barrier before global
  teardown; unsupported live remote deletion must fail-stop.
  No claim that the normal vendor shutdown ordering is race-free
  or that self-deletion while holding resources is safe.

Reproduce:
```sh
d="$HOME/deps/s31-research/wifi-first-20261127"
python3 experiments/s31-native-radio/wifi-task-teardown-audit.py \
  "$d/codex-runtime-next-01/repro-01/runtime.o" \
  "$HOME/toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-"
```

Marker S31_WIFI_TASK_TEARDOWN_STATIC_PASS; execution_allowed=false.
The checker validates exact hash, instructions and relocation evidence,
not complete control-flow coverage or runtime synchronization.
