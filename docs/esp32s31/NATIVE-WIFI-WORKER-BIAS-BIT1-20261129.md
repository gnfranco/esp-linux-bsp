# Fixed BIAS reg1 bit3 transition candidate

Linux 3277b02dc8b34ddec38ec549192da206f674f560; BSP parent 1d8e17c572de8f67d2f7ed22d71f127c92555d41.
Previous physical trial qualified fixed idempotent stores. New
mutually exclusive default-off esp,phy-bias-bit1 profile allows
fixed ioctl after BIAS_TEST, with reg0 unchanged. Fresh double
baseline, reg1 0x77 -> 0x7f -> 0x77; double reads of both bytes
after each store, exact echoes, full live grant/FE/clock/analog
checks and remaining-deadline budget. Attempted state is latched
until complete verification; uncertain completion quarantines
without replay, including expiry. No PMU write or RF permission.

Vendor uses 0x7f for reg1, following reg0=0xaf; isolated bit3
meaning and electrical reversal are not documented. Espressif
board schematic (https://dl.espressif.com/schematics/esp32-s31-function-coreboard-1-schematics.pdf,
sheets 1/2) confirms USB-UART RTS/DTR auto-program EN/BOOT.
Hardware reset via EN and restored flash have previously been
verified; remote total supply removal is not established.
A limited digital characterization is NOT proof of electrical
reversibility or RF quiet. No claim of calibration. Any uncertain
completion must abort and use existing independent bench recovery.

Codex timeout 240 s exit 124; independent build and model PASS.
Strict checkpatch 0/0/0; 11 model groups normal and ASan/UBSan
PASS including fault injection after both stores, deadline/grant
loss, expiry and no blind writes. Prior bias-test/read guard
binaries reproduced byte-identically. New guard links 122 ROM
assignments and reports RF_EXECUTION_ALLOWED=false.
Kernel XIP 4261580 bytes SHA256
656adc14f935d3ee3d7135d5693af0ee9490fcdd448e7a5f28b5aaf3b5c93f76.
DTB 12272 bytes SHA256
10969a7dfa423e350f5364084d838d46f913fe0a188dbf4796a13f0c4b5abbfb.
Guard gzip SHA256
8aad70e194f131e55ccaa2b4cd29f9704b6e83f5bdf5008acefba52ddd4c4e30.
Private artifact directory linvora-dev runtime-worker-bias-bit-01.
Physical trial pending; only a verified observed transition and
inverse on the actual device can qualify digital readback.

## First physical attempt: failed; recovery successful

Linux 3277b02dc8b3 / BSP d1d2543. Candidate and rollback
hashes verified. First hart reached BIAS_READ and BIAS_TEST
success: both 0x77, latch 0x00c10866. The new operation
then reached attempted-change state but failed before the
complete digital transition/inverse verification. At uptime
52.749813 kernel logged `bias-bit1 change attempted;
restoration unverified`, then owner pinned/quarantined.
No explicit command echo or data mismatch was logged; exact
failure phase and actual reg1 value at failure are unknown.
Do not infer that 0x7f latched or that 0x77 was restored.
The second hart was not tested. No PMU write or RF permission.
Candidate rc=1; automatic rollback exact two spans and five
slots PASS; stable RV32 SMP runtime with eth0 present, UART
free, FINAL_STATUS=1 (candidate failure, not rollback failure).
Evidence archive SHA256 ec5d9d9c68c70a10366295fad4c23657847ffb2fe367c649afdd2ddfd46aab0b.
Private copies checksum-verified on Orion and linvora-dev.
Do not repeat changed-value write until cause is established.
A separate previously qualified BIAS read-only run is used
to check post-reset digital baseline; this is not electrical
proof. Add failure-only stage diagnostics before any further
changed-value attempt; preserve full grant checks and quarantine.

## Post-reset digital recovery and next diagnostic

Independent rerun of previously qualified BIAS read-only
profile Linux f2d3c378d271, with no BIAS slave writes,
confirmed reg0=0x77 and reg1=0x77 on both harts, final
BBPLL latch 0x00c10866. Dwell 1104/1109/1019ms;
cumulative SAR 3113/6159/6500. Candidate rc=0, rollback
exact two spans and five slots verified, stable runtime
PASS, UART free, FINAL_STATUS=0. Archive SHA256
9750de9f2dcd7d6af3f3e36c1754543984f4801fa428697dcfde0f8942675d8e.
Both private copies verified. This establishes post-reset
readback baseline, not successful in-lease reversal or
absence of analog effects. Board remains on stable image.

Linux diagnostic follow-up f35defc55a92129a4987b00902428e54c3249279
adds failure-only phase/command/latch, time margin and
sample/clock mismatch messages, without extra MMIO or
relaxation of guard predicates. Checkpatch strict 0/0/0,
11 model groups normal+ASan/UBSan PASS, kernel build PASS.
Diagnostic XIP SHA256
8fb79bb7d481b4a6e6f3a6aa03e94fdf334c4e861491e05badc4c98c1adc04dc.
Not flashed or physically tested. Next: qualify full-check
path on unchanged BIAS values as a control; localize the
failure and review before any further changed-value attempt.
PMU reserved nibble and RF initialization remain blocked.
