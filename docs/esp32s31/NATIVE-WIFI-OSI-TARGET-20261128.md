# Native Wi-Fi OSI services: physical target qualification (2026-11-28)

Tested the integrated RV32 ILP32F executable from BSP commit
0506b21a5f6ae21092374617f7f262a4f5a2ec1f, built in
osi-services-repro-05. No changes to the task implementation.
Executable SHA-256:
60b7d3d5542f8f770a6598dfe98fabf5c8d2c72c8b6e1cd039bc51d8a5eef93e.

## Procedure and result

- Orion physical UART, ESP32-S31, verified original Lab v1 five slots
  and both complete rollback spans before writing.
- Reused the previously qualified combined F-only kernel and DTB
  (kernel SHA-256 f629735cb2b1e56a3909515f22692dd6782a4b5bd975be71cdc93675d6fbc519;
  DTB SHA-256 782fb1aa5af5af721aeae84d84e83e75331d05eea0ef5862d8cfcaa23a85529d).
  Both verified after flash. No changes to rootfs or USB media.
- Target profile: Linux 6.18 RV32, two online harts, F advertised on
  both, CramFS read-only root, eth0 present.
- Transferred exact executable through UART into temporary tmpfs,
  checked decompressed SHA-256 on target. Ran three independent
  process invocations in the same boot, all exit status 0 and
  S31_WIFI_UNPUBLISHED_OSI_SERVICES_PASS. Synthetic worker, queues,
  internal allocation mock, semaphores/TLS, timing and cleanup;
  not vendor ppTask, real RF, or DMA validation.
- Removed temporary artifacts and unmounted temporary tmpfs, checked
  unchanged boot ID, both harts and eth0. Kernel-log screen matched
  zero records in candidate UART and candidate log.
- Restored original DTB and kernel complete erase spans (12288 and
  4304896 bytes), verified both exact spans and all five original
  components. Restored runtime verified, zero screened alerts.
  UART free, final status 0.

Three successful process invocations in one boot are not three
independent cold boots. Separate task-only negative tests and CPU
affinity tests remain host-qualified only; the integrated target
worker was unpinned. No vendor radio execution, RF, IRQ/spinlock,
PHY or real DMA qualification. The unpublished 43/126 table remains
experimental and is not authorized for vendor publication.

## Evidence

Private summary archive on Linvora-dev:
~/deps/s31-research/wifi-first-20261127/task-lifecycle-bench-01/
bench-evidence-summary.tar.gz
SHA-256 09ad686406689c3b0ef82d3498ea03aaaf5566a5818f27a7182fbad158f52c5c.
All archived files independently hash-verified after transfer.
Includes runner, session, candidate and restored logs, flash
verification and manifest. Raw UART (not included in summary)
retained privately on Orion at
~/source/build/s31-wifi-task-lifecycle-20261128/candidate.uart
SHA-256 9dfd1c55bae340370e7cc596a5b4b90e38773e225d244e0a3f6070815b879da7.
Do not publish raw serial logs or hardware identifiers.

Next: qualify remaining ABI assumptions, logging callbacks,
IRQ/spinlocks and PHY clock resource ownership. No RF scan yet.
