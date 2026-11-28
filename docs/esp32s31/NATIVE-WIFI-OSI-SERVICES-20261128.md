# Native Wi-Fi: combined OSI thread services and PHY audit

2026-11-28. Continuation of NATIVE-WIFI-ROM-INIT-GATE-20261127.md.
Four isolated Codex Sol tasks: queue and event completed (status 0);
semaphore wiring and PHY audit timed out (124), but left code and
partial test evidence. Supervisor reviewed, corrected, reproduced
and combined the useful results. No completed independent final
code review claimed.

## Actual implementation and evidence

- Queue: seven thread-context callbacks, copy-based ring, front/back,
  nonblocking/finite/forever waits, count, generation tokens.
  Added experimental aggregate 64 KiB budget (metadata + payload)
  and maximum 32 queues, checked before allocation under guard.
  Invalid handles fail; busy delete aborts deliberately, not silent
  success. Zero-size items allowed. No ISR or Wi-Fi-specific queue
  callback wired. Test FIFO/front/wrap, timeouts, 10000 transfers,
  stale tokens, bounds, busy deletion in child process.
- Event group: five callbacks, eight groups and 16 waiters per
  group, 24 usable bits, any/all, clear-on-exit snapshot semantics:
  all eligible waiters see the same pre-clear bits. Generation
  tokens, timeout and fault handler (NULL handler aborts).
  Busy delete leaves group intact and reports fault. No event post.
  Tests include simultaneous waiters, invalid bits/handles, timeout,
  group exhaustion. Corrected version gate and timeout overflow check,
  and disabled cancellation in test threads.
- Semaphore: five callbacks using existing tested osi-sem service,
  32 generation-tagged handles, borrower counts, lazy per-thread
  counting semaphore (capacity 1, initial 0), explicit delete of
  TLS-owned token rejected. TLS teardown closes and drains borrowers.
  Invalid operations and busy delete latch faults. Quarantine partly
  destroyed objects instead of reusing them; close/drain failure
  in TLS destructor aborts. Tests check timeout, full, stale handle,
  bounded allocation, busy delete, TLS teardown and borrower wakeup.
- All callbacks are thread-only, cancellation disabled by caller,
  typed handles must not cross service classes, one process lifetime.
  POSIX scheduling is not FreeRTOS priority inheritance or ISR
  equivalence. Bounds are experimental, not measured radio demand.
  Runtime must stop on faults; no generic production fault recovery.

Combined unpublished v9 table: 32 non-null callback fields and 94
null fields, enumerated from actual preprocessed pinned IDF header
with S31/HE configuration. 10 allocation, 5 mutex, 7 queue,
5 event group, 5 semaphore. Version/magic unchanged. Coex allocation
fields still partial. Test exercises the actual three initial
calloc payload sizes 68/1560/332 with a mock aligned heap backend,
not physical SRAM; invokes mutex/queue/event/sem in one process,
frees all, closes allocator, verifies all other fields NULL.
No table publication, vendor execution, ROM mapping or RF.
126 callback fields is the table's total; not all 94 remaining
are necessarily needed by the first scan. No percentage of overall
Wi-Fi readiness inferred from field count.

Reproduction from this BSP worktree:
```sh
d="$HOME/deps/s31-research/wifi-first-20261127"
experiments/s31-native-radio/resources/build-radio-osi-services.sh "$HOME/deps/s31-research/radio-demand-20261127" "$HOME/toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-" "$d/osi-services-repro-new"
```
Pinned WiFi, coex and BT header blobs checked. Normal host and
ASan/UBSan with leak detection PASS for all three new services and
combined table; four static RV32 ILP32F ELFs built and exact ISA
attributes verified (no D). Target execution not performed.
One intermediate event negative test failed because test set version
before checking rejection; corrected and reproduced. All final
19 manifest entries verified; integrated ELF reproduced byte-identical.
Final outputs osi-services-repro-03, log osi-services-repro-03.log:
manifest SHA256 5a2b96f339145048cf815125fb434dc59a960f93fa60c52bc93db260be7ee3e4
integrated RV32 SHA256 b0af903a7d3385a70850025998cc5a923eb74ab3d2dc20189ae18cc7cfd77168
field inventory SHA256 a398919be78f7959248e66d9b089f9255da610f8cf7a15c52d8e760ca33e6029.
S31_WIFI_OSI_SERVICES_REPRO_PASS and
S31_WIFI_UNPUBLISHED_OSI_SERVICES_PASS.

## PHY resource audit

New wifi-phy-resource-audit.py verifies nine exact source SHA256s
and 22 ordered source checks; EXECUTION_ALLOWED=false. Reproduced
on Linvora-dev; log codex-phy-next-01/verified-audit.log SHA256
034778a99a7c39b94d1a0b85cb711473d80ecc607352557660401e6a5732d140.
Wi-Fi clock deps: MAC/APB/BB/BB44M/coexist/BB80X1/SOC PLL gate;
PHY: common and private FE, SOC PLL and analog I2C; calibration
has additional WiFi and BT/802.15.4 dependencies even for WiFi use.
Verified source paths for enable/disable, MAC reset, shared
power/clock refcounts, PHY enable and calibration, BB configuration.
The source checks cover conditional branches; do not infer
which branch runs on S31 until exact configuration and register
ownership are resolved. Existing Linux clock/reset drivers use
HP_SYS_CLKRST and CNNT_SYS regmaps (including existing USB/Ethernet
peripherals). No direct register writes or clock/reset ownership
changes. Do not copy IDF reset/clock code blindly into userspace.
Eight additional official pinned Git blobs retrieved and checked:
esp_modem_clock.h, periph_ctrl.h, modem_clock_impl.h, modem_clock.c,
periph_ctrl.c, esp_phy_init.h, modem_lpcon_ll.h, modem_syscon_ll.h.
Private phy-resource-sources-02/sources.tsv, SHA256
f3fbb46b420811d13d2fb8fea33d3ec2a40ac5f45ead0ecb0bd462f5998ff293.
Next establish exact S31 conditional configuration and ownership
of power/clocks/registers, IRQ delivery and spinlock semantics.
Audit only; no new kernel build or physical flash change.

## Next experimental gate

Do not implement all remaining callbacks indiscriminately.
Inventory first-init/scan reachable callbacks, prioritizing
task create/delete/current, real spinlock and interrupt semantics,
timer deadline/legacy ABI, PHY/calibration/clock, event delivery,
NVS/config and safe ROM execution domain. Reuse typed services.
Validate narrow ROM getter entry and instruction/ABI evidence before
any controlled invocation; separate ROM state and MMIO mapping,
never broad raw MMIO or blanket SRAM clear. New combined table is
not publishable. Need a real resource broker, DMA ownership,
quiescence and rollback, then first real RF scan. No full
peripheral campaign before Wi-Fi, per user decision.
