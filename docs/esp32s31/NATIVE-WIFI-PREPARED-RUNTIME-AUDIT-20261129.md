# S31 PREPARED baseline runtime audit and LP CPU evidence

Continuation of NATIVE-WIFI-PREPARED-PM-20261129.md.
Kernel b1fee50230813c4ee000db2fa66318beeb50b7bd.

## Implementation and review

The boot-only staged write journal still requires SYSTEM_SCHEDULING.
The observation helper is factored out for a fixed read-only runtime
audit, restricted to the verified IDLE owner. The root device's
admin-only sysfs runtime_audit attribute is added after successful
probe, and removed/drained before freeing the backend on clean detach.
No write callback, raw user-selected address, vendor call or runtime
clock activation. The LP CPU samples are obtained by double reads of
already mapped PMU and LP peripheral windows at baseline, held,
restored, and from userspace. A mismatch fails the observation rather
than guessing. The reads do not constitute a firmware ownership grant.

Pinned IDF register sources:
phy-pmu-sources-05 pmu_reg.h SHA256
b1a04a306b9d7ee908e2f7b083d42b7a634f8687b6ee034cfe6f54f385e0d816;
phy-adc-clocks-10 lp_peri_clkrst_reg.h SHA256
01c0a0541a373bf3aef7f456d4eabb1b496094fb3c83b79c9f0cde4b68ee0205.
PMU LP_CPU_PWR0 at +0x1ac: WAITI_RDY bit0 RO, STALL_RDY bit1 RO,
FORCE_STALL bit18 RW. LP_CPU_PWR2 +0x1b4 is wakeup enable.
LP_PERICLKRST CPU_CTRL +0x4 bit30 is clock force-on; not clock telemetry.

Codex CLI 0.172.0 gpt-6.2-astra medium, read-only review: no concrete
correctness blocker found in audit callback, detach lock/devres lifetime,
or boot-only write path. Selftests with ASan/UBSan PASS (including 70
journal and 70 session injected faults). Strict checkpatch 0/0/0;
git diff --check clean. Final xipImage/dtbs incremental build PASS.

## Physical bench

Kernel SHA256 193ef7c157f3f86543cdc87102528e13e6e1c91eb44a4077195290d932286f2f
(4323084 bytes); DTB unchanged SHA256
861e5277c1df001d8a0f675984572037639dcdbb49bb51f431c6f0b1f9cda6ed.
Delta SHA256 17882a708b100e407ef1e52ed91b04931e9a1b264b2787b464bb48ad1f367fd6.
Original five slots and exact spans verified. Candidate verified.
Baseline, 50ms held and restored boot observations all:
pwr0=1ff00001 wakeup=00000000 ctrl=00000000.
Three independent cat processes returned identical runtime audit:
idle_baseline=1 lp_pwr0=1ff00001 lp_wakeup=00000000 lp_ctrl=00000000 lp_waiti=1 lp_stall_ready=0 lp_force_stall=0 lp_clk_force=0 devmem=1
S31_RUNTIME_AUDIT_PASS. Both HP harts and same boot ID preserved.
Two masked IRQ actions and five MMIO claims observed; suspend request
rejected; clean unbind removed audit attribute and all owner claims;
runtime rebind rejected. No screened kernel faults.
The observed LP is waiting with wake enables clear, not positively
force-stalled. Clock force-off bit is not actual clock-off evidence.
No proof yet of autonomous firmware exclusion or general RF quiet.
No persistent clock hold or vendor/RF activity in userspace.

Original exact spans and five slots verified restored; runtime reset
verified; UART_FREE, FINAL_STATUS=0. Evidence replicated from Orion
s31-prepared-runtime-audit-20261129 to linvora-dev
prepared-runtime-audit-01/evidence-summary and all manifest entries verified.
Archive SHA256:
3ef3381c8455e7ac8440160f66e41b8c737ff0423068f34b06b25d23eb6eefe8.

## Restricted profile for next no-vendor experiment

wifi-prepared-restricted.config merges against the current experimental
kernel config; olddefconfig verified DEVMEM, DEBUG_FS, MODULES,
OF_OVERLAY, OF_DYNAMIC, IIO, BT, REMOTEPROC, UIO, KEXEC and CPU_IDLE
disabled, WIFI_IRQ, SMP, MMU and PM_SLEEP retained. This is a separate
experiment, not a production config; not yet built or flashed.
Fragment SHA256 c1d4de9baa67d3a64d4462dfb12856eea16e01c3784629d82021eb5e5d581bda.
Result config SHA256 2e6a9d6fdd001cc49c4a8848389fad090fc6f6c4c916463d3231967fd4d0231f.
Initial olddefconfig failed due to relocatable bison data path; corrected
BISON_PKGDATADIR to existing extracted tool package and rerun PASS.
No new host packages installed.

Next: validate restricted build and boot, determine a documented LP
force-stall/admission contract (including acknowledge and safe release),
and exclude analog/SAR competitors before any longer no-vendor
physical PREPARED hold. Do not equate WAITI with a durable grant.
