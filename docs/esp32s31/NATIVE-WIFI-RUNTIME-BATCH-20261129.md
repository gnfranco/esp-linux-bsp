# S31 accelerated runtime/PHY integration batch

Continuation of NATIVE-WIFI-PAU-CONTROL-20261129.md.
Avoid one candidate flash per small observation. Group runtime admission,
clock lifecycle and CPU-only calibration ABI into a restricted F-only
candidate, with negative admission control first. The positive hold
remains contingent on a real reservation producer, not matching samples.

## Boot provenance

Exact flash-verified lab manifest pins U-Boot 7c053400864fbe0e8479a5ab6cebfa57441e906c
and OpenSBI 0940d8a5834d02b93e2be0e60ef6505767862875.
On Orion, identified all three executed firmware payloads:
- SPL: s31-uboot-rfc-validation/spl/u-boot-spl ELF SHA256
  f81077e6ec23571d72f720888a3d8b8150890509b84a54f54b614b67c79a7692.
  objcopy -O binary matches u-boot-spl-nodtb.bin
  40f5f82538e14dde6e12e7793b44fa71f6bbeacaf8b7dcee97341a31d8da3f43.
  Concatenating the build DTB reproduces original u-boot-spl-dtb.bin
  4c3d7a579270be8e008c9db2ff623f2dce31c085b19b3b66b5bdc7ad89d17e84.
- U-Boot proper: esp32s31-board-20261124 build u-boot ELF SHA256
  91c198b558b2ae28806aaba359def429a3c373bdf122ed6fbdb3b1277b999060.
  Original recorded objcopy --gap-fill=0xff -O binary (not default
  gap fill) reproduces extracted FIT payload
  bea0c4b1020bb951a2f141535166655267c1b186cdfdcda8e10a3070b4080646.
- OpenSBI: s31-reboot-validation/opensbi-rom/platform/generic/firmware/
  fw_dynamic.elf SHA256
  467d8e22b81a71656a3f4a4617f768406a8eadb6e2f4cc6fd35739bc22820ba8.
  objcopy -O binary reproduces extracted FIT payload
  0e179f805a5272b5d3d3bbdb1fb81a79a564a5fc4b3dcb4a4f17715c8b5009fa.
  This resolves the earlier mismatch with two older builds.
  The actual reset callback calls ROM 0x2f800094. Local patch SHA256
  8278c4e2c811e822ebc853ec3e9dfce3e735161a0a546e6687fc857b9c11a613.
  Early/final disassembly confirms APM setup, reset/HSM registration
  and supervisor privilege mapping.
Private disassembly and hashes in Orion s31-runtime-batch-20261129.
These identities do not qualify every ROM call, LP_SYS bus completion
or exclude re-arm paths. No new firmware flashed.

## Parallel CPU-only calibration ABI

New experiments/s31-native-radio/build-phy-cal-abi-preflight.py,
phy-cal-abi-preflight.c and phy-cal-abi-recording.c. Verify pinned
SDK public/private header and archive hashes. Use actual public
SDK structures with dependency-only config/error shims; extract exact
private function declaration and rename to recording double, separate
translation unit. Compile-time checks: init 128 bytes, cal 1904 bytes,
version/MAC/opaque offsets 0/4/10, 4-byte mode, FULL=2.
Conservative synthetic globally administered unicast MAC candidate
validation (not proof of physical factory identity). Aligned 16-byte
storage with 16-byte guards both sides; zeroed version/opaque; 4 bad
MAC and 32 guard-corruption cases. Call double validates all 128
input bytes, zero storage, pointer order and full mode, writes only
opaque synthetic output and preserves four raw result codes 0/1/-7/42.
Verify input/MAC/guards unchanged. No real calibration entry linked.

Host normal and ASan/UBSan PASS. Static RV32IMAFC ILP32F executable,
no unresolved symbols, real proprietary phy_get_rf_cal_version
disassembly is only li a0,102; ret. No actual register_chipv7_phy
or phy_close_rf symbol. Final ELF SHA256
91d45097e5ca01b55aa28e9ca9cb45d6fac0f4365581dadddccd39b3c551c0c7.
Stripped SHA256 d9d836151da94c1a172b01fb244e5a434d403adde83c2bdca405ccad604475ff.
Build in private fresh directory:
    python3 experiments/s31-native-radio/build-phy-cal-abi-preflight.py --output "$HOME/deps/s31-research/phy-cal-abi-repro"
No proprietary object, binary or init payload committed.

First smaller ABI test attempted on original image without flash;
profile refused before uploading/executing because original kernel
announces rv32imac (no F). UART released, no target changes. This is a
successful admission refusal, not physical ABI execution. Bundle the
final ABI test with next F-only candidate; do not override ELF ABI
or flash separately merely to read version metadata.

## Integrated milestone

Codex gpt-6.2-astra medium read-only plan timeout300, exit0,
217.50s. Full private codex-plan.log. One fixed 1000ms target dwell,
independent kernel owner, no caller token, no renewal during a hold,
no vendor activity. Separate positive external grant, full PREPARED
verify, partial-prefix quiet and final IDLE check. The timer is a
scheduler target, not a hard physical bound. Generation invalidates
stale expiry work; fail closed on uncertainty and pin claims.
Kernel interface not exposed until real grant provider and lifecycle
integration are reviewed. Missing: exact boot/LP/PAU re-arm exclusion,
qualified LP_SYS access, SAR/analog ownership; no speculative MMIO.

First candidate: restricted F-only negative control (no external grant
=> no writes/pulses), compose existing observations, ABI preflight and
PM/detach regression. Positive candidate only with proven firmware
handoff, independent grant, checked release and zero calls. Require
same boot ID, both harts, verified restoration of all changed spans.
Separate follow-on: actual pinned regulatory init data and factory MAC,
critical callback ABI, shutdown completion, then calibration entry.

## Runtime orchestration implementation

Linux experiment/s31-native-wifi-irq-broker
8857195de0167e3f85f6903e6e197e3902599905.
Codex workspace-write scoped implementation timeout300 exit0, 222.49s.
New drivers/soc/esp32s31-wifi-runtime.h, selftest runtime.c and Makefile.
Uses the actual existing prepared journal and lease, with independent
owner lifetime, external grant check exactly 1, bracketing each resource
take/drop, separate full/quiet/final-IDLE callbacks, generation and
owner-owned timer scheduling. No renewal of a live generation; model
allows a new session after verified release. Caller serializes and drains
queued work, must implement per-write grant checks. No actual driver
attachment, physical grant, delayed-work instance, or new sysfs API yet.
Supervisor added backwards-clock fault and loss during timer arm tests.
Success trace 18 forward writes, 17 reverse writes, one reset pulse,
zero vendor calls; 1000ms target and late service at 1075ms modeled.
28 pre/post resource grant boundaries, 70 injected journal failures/drift,
plus admission refusal, partial rollback, quiet failure, expiry/owner
loss, stale generation, final baseline mismatch, clock regression and
timer arm faults. Normal and ASan/UBSan all four lease tests PASS
independently outside Codex sandbox. Codex sandbox needed detect_leaks=0;
independent sanitizer run did not disable leak checks. Checkpatch strict
per-file 0/0/0; staged patch only generic FILE_PATH_CHANGES reminder
(MAINTAINERS reviewed: experimental driver not assigned; no upstream
maintainer change), ignored only that message for 0/0/0.
Private runtime-batch-01/codex-runtime-impl.log and final-selftests.log.
Both experimental branches published. No new flash or RF operation.
Next grouped candidate must integrate fail-closed admission and test
the final CPU-only ABI binary on restricted F-only kernel, then actual
positive runtime hold only after external grant and release proof.
