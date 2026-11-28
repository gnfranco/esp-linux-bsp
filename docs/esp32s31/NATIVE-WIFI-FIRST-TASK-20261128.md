# Native Wi-Fi first-task ABI and time services

2026-11-28, continuation of NATIVE-WIFI-OSI-SERVICES-20261128.md.
The exact pp_create_task disassembly confirms a Wi-Fi-specific
200-item, 8-byte queue; the returned wrapper is dereferenced at
offset zero to obtain xphyQueue. Pinned esp_private/wifi.h blob
6047ad67a1f54a561199e81e0a63eef2ae98e0db defines handle and storage
pointer fields. Implemented both wrapper and storage allocations
through the existing internal allocator, no general-heap fallback.
Thread-only queue; no FreeRTOS StaticQueue_t equivalence, no ISR or
DMA qualification. Wrapper lifetime requires drained callers.
Busy deletion aborts. Reused wrapper addresses cannot detect stale
wrapper pointers. Bounds remain experimental.

Codex Sol completed four timing callbacks with status 0:
task_delay, task_ms_to_tick, esp_timer_get_time, log_timestamp.
Absolute monotonic deadlines, explicit tick period, overflow checks.
Signed tick-conversion overflow returns -1; EINTR retry untested.
Not a task creation/deletion implementation.

Updated build-radio-osi-services.sh produces 38/126 populated
fields, 88 null. Individual and combined host tests and ASan/UBSan
with leak checking passed. Five RV32 ILP32F static ELFs built.
Integrated test exercises 200 sends/receives, full queue, stale
token, invalid sizes, internal allocation exhaustion and cleanup
on mock backend. No target execution or table publication.
Private osi-services-repro-04.log ends S31_WIFI_OSI_SERVICES_REPRO_PASS.
Manifest SHA256 4d49324460654660d1c30182cef75f3f82876a797514fa944003704248059a00.
Integrated ELF SHA256 25d76a3089372cac42e698e5e808fcc73575c3fea747b7249cd944e2eb736b99.

wifi-first-task-path.py verifies exact closure and header hashes,
callsite instructions, queue wrapper ABI and S31 capability macros.
Private first-task-path-01.json.log SHA256
2fd6e53a860715b52eda7ba355899c438939612bcd9f058d5bea9260e5a5b026.
Marker S31_WIFI_FIRST_TASK_PATH_PASS, execution_allowed=false.
pp_create_task calls ppTask with configured stack size and
max priority minus two; deletion has a semaphore handshake plus
manual paths. NVS load conditional on menuconfig. Logging fields
332/336/340. S31 has independent modem and calibration clocks;
software power-domain macro absent from pinned soc_caps.h.
Full build configuration, hardware ownership and indirect call
graph remain unqualified. No independent final code review.

Next: actual task lifecycle, logging callbacks, IRQ/spinlock and
PHY clock resource ownership. No new flash write or real RF scan.
