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
