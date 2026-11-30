# Native Wi-Fi: powered PBUS readback (2026-11-30)

Continuation of NATIVE-WIFI-VENDOR-SEQUENCE-20261129.md. Linux parent 40cdf55113c33c8bd7b3a6e1db0c1ad72a6bedff; BSP parent ab4bb68430dd11f080070b92f442ace96b273dff. No new PBUS store is admitted.

## Implementation

Default-off esp,phy-pbus-read requires esp,phy-rf-observe and therefore its RF-power, FE and worker prerequisites. Exact claimed FE resource is 0x20100000/0x8a8 for this profile, 0x894 for the old profile; no generic MMIO access. After both SDM reads and inside the existing 30 ms observation window, double-read the six configuration words 0x854..0x868, mode 0x88c and five readback words 0x894..0x8a4. Existing full RF/resource/lease checks bracket both passes. No latch store, PBUS command, timing change or new analog transaction. Data drift or unavailable words refuse the observation with the existing normal inverse; lost context follows existing quarantine. No extended observation budget or UAPI change.

Host exact worker logic model (normal and ASan/UBSan): 171 RF power, 15 original observation and 5 new PBUS readback cases PASS. New cases cover exact 24 reads, no writes, late data drift, unavailable read, lost grant and phase timeout; profile rejects missing observation prerequisite. Independent BBPLL model PASS. Strict checkpatch 0/0/0. Kernel XIP build PASS. DT overlay alone emits address-cell warnings because it does not contain the target root's cell declarations; merged DTB verified root address/size cells = 1/1 and exact decompiled diff contains only opt-in property and FE resource size change.

XIP 4273868 bytes SHA256 272ccc9e433486db4047a72bde6b5a3b01673786a9bb073d02de864323f25ccb; DTB 12330 bytes SHA256 5d581219673ae898b8c8fec82e412749f1d9a5a2b47ffea44a42934dcf456da8. Exact rollback spans 0x300000/0x4000 and 0x500000/0x414000. Private Orion s31-runtime-worker-pbus-readback-20261130. First physical attempt verified candidate flash and booted with correct eleven claims including 20100000-201008a7; old host assertion incorrectly required 20100893, so stopped before worker calibration. Full flash and original runtime restored (FINAL_STATUS=1 is harness refusal). Preserve logs in attempt-01. Correct only the assertion and repeat identical candidate; no new kernel build.

## Next write boundary

The known FE force-off and frequency-disable checks call s31_worker_freq_check, which requires WIFI_BB_CFG at 0x20109c18 to be twice-read zero. This also excludes the conditional work-mode ROM path that reads bit1 and touches unclaimed 0x2010702c. Recheck that condition immediately around any later PBUS mode transition. The existing RF clock/BIAS checks also imply this invariant. This is a control-state qualification, not proof of RF silence. Prefer one uniquely observable target (selector 2, bank 1, readback FE+0x898 bits 8:0, vendor target value 0x100), with original 0x000 restored and exact mode/config/latch/other readback preservation before any further stage. Selector 5 banks share one readback field and must not be treated as independently restorable. The direct MMIO command latch inverse is not yet qualified. No raw/general PBUS write grant, no RFPLL claim.

## Physical qualification (same image, corrected harness)

Linux commit 834c80764697064002212fe95c75291dac07a595. Both-hart powered readback PASS: command/status 5ffa0000/00800a50; mode 3ff87fff; config 06050400/110f0e07/16151412/1d1c1b17/2826251e/2d2c2b29; five raw field words all zero. These match the vendor reference pre-clear snapshot exactly, including all 11 distinct observable fields. Observation time 14859/14128 us. Both-hart final BBPLL healthy 00c20866; three BBPLL and runtime cycles PASS; handoff and original flash restoration PASS; original Linux runtime PASS, UART free, FINAL_STATUS=0. No native PBUS writes.

Private Orion session SHA256 867bdef2fe3199bcf6dd66cbf2b1d7a514c649a2c3aa818bd8e51e971e847a5c; owner 14196509ed93c096a8c494a84ca4cd5f9c5091eef884bfc282c8e1e3955aa0f6; UART a2b5ba9e4cf6ed7e6738b03edccf45ba9914c6c22f1ef870431f1f7e9c1dc8a6; restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c; first-attempt session f678c236f57d0733ccffbd336907f2ddb464bb8f1b3d067c47f8af3f6f93971e. Read-only Codex review completed status 0 (first invocation waited for stdin, corrected with /dev/null); agreed on fixed single target, strict mode/latch checks, separate bounded cleanup margin, alias exclusion and retained uncertainty on lost context. No Codex edits.

## Vendor single-target inverse qualification

Standalone vendor-phy-oracle-pbus-inverse on Orion s31-phy-oracle-pbus-inverse-20261130. The trial uses pinned ROM helpers in the official calibration context before the normal PBUS clear. Exact pre-state matches the Linux readback. WIFI_BB_CFG twice-read zero at every boundary excludes the additional work-mode branch. First attempt refused before target write: debug entry changes status from 00800a50 to 40800a50 (bit30); all other expected mode and readback values matched. Original flash/runtime restored. First UART digest 3a4c8ff91f6280637a09b8362eb3a333aca964aab608cc83b60484a461caefcf. A preflight-only retry refused due to existing read-only prefix backup; preserved original manifests/logs and regenerated from verified full backup. No flash written on that preflight refusal.

Corrected reference physically passed six exact 14-word snapshots (latch / mode / status / target FE+0x898):

| Stage | Latch | Mode | Status | Target |
|---|---|---|---|---|
| Initial | 5ffa0000 | 3ff87fff | 00800a50 | 00000000 |
| Debug | 5ffa0001 | 3bf87fff | 40800a50 | 00000000 |
| Fixed store | 5ffac009 | 3bf87fff | 40800a50 | 00000100 |
| Inverse | 5ffa8009 | 3bf87fff | 40800a50 | 00000000 |
| Work mode | 5ffa8008 | 3ff87fff | 00800a50 | 00000000 |
| Latch restored (trigger clear) | 5ffa0000 | 3ff87fff | 00800a50 | 00000000 |

All six configuration words and other readback words unchanged; vendor target accessor independently returned 0/0x100/0. Exact latch inverse and mode restoration now qualified in ESP-IDF reference only. Original 13-stage RFPLL calibration then passed. Corrected ELF c844ffcd9d1f6a3b6fb9677c9a138edcef388386372a7d60511f23be7f361eb5, app 8b4f74d293d062319a0054e0a301f7b18d84b440ea836884c23a4a9b2a8c0cf2. Oracle log 6a90e5a8cade1419b12f4e93c40f39e606c076a96d4fbe8217fa96a582163e2a, UART 6603ad1afe00b8bb792a7975fcbd59e1569578cb427cb645969fa664d063f927. Whole flash digest restored.

Native next step: add default-off fixed single-target trial gated by the physically qualified readback, not general MMIO. Linux existing FE force-off checks compare exact status 00800a50 and will need a narrowly scoped stage-aware contract for observed bit30 (never relax other bits or allow arbitrary status). Require bounded busy polling, live grant and deadline checks at every store, reserved cleanup time, exact 14-word snapshots before/after mode and target transitions, attempted-store tracking and quarantine on uncertain completion. The native candidate must restore all values before RF power-off and BIAS inverse, then verify both BBPLL masters, SMP, PSRAM, prior peripheral checks and original full flash rollback. No native PBUS write or RFPLL success claimed yet.

Final vendor trial rollback: whole original 16 MiB digest PASS, restored Linux runtime PASS, UART free, FINAL_STATUS=0. Session SHA256 dbad0a1fd198e2a4842d0c8f3722b1fde81950322ec938b38a076e4a767203ca; restore verify 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c; restored runtime c66f91234e933d20a361cc63c53fb76f4c4ab5defd2e6e12aac7003ec0ec8607.
