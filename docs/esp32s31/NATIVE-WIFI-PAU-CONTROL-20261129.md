# S31 PAU control-plane physical observation

Continuation of NATIVE-WIFI-ANALOG-IDLE-CLOCK-20261129.md.
Kernel 0e8fb6d23d1f9424d638f7e6743c1c797a5ef5e5.

Codex read-only review gpt-6.2-astra medium, timeout300, exit0,
166.22s. Reviewed pinned PMU and HP headers, BSP/DT, OpenSBI
APM and hart start. LP_SYS access not qualified by prior LPCON or
LP_AON_CLKRST reads; no PAU or LP_SYS read in this experiment.
Added explicit default-off esp,modem-pau-snapshot, dependent on
existing restricted analog snapshot opt-in. No new resource
mapping or hardware write. Double-read five words from qualified
HP_SYS_CLKRST and PMU with journal checks bracketing both reads.
Report raw control, five transition backup/retention enable pairs,
backup FSM field and no exclusion/link-head qualification. The
read-only admin runtime attribute shares the independent owner
lifetime and mutex and is removed on detach.

HP REGDMA +0x80 clock/reset bits 0/1.
PMU +0x24 mask 0x60001800, +0x64 0x20000800,
+0xa4 0xc0003000 covers all ten backup and retention enable bits.
PMU +0x1c4 backup FSM bits 17:13. State 1 is the SDK default,
not a documented outstanding-work/drain acknowledgment.
No inferred ownership from these observations.

Initial build needed linux/bitfield.h for FIELD_GET; corrected.
Final XIP/dtbs incremental build PASS, strict checkpatch 0/0/0.
Exact transition predicate extraction test: 96/96 single-bit
cases normal and ASan/UBSan, previous selftests and analog
predicate 24/24 normal/sanitized PASS.
Restricted config unchanged. DT overlay adds only opt-in property.

XIP 4237004 bytes SHA256
ec00c7378988ce86f6836a68859d30aefeb3dd82583ffaeb15cff7d40ec8a0ba
DTB 11732 bytes SHA256
4efc8acba08e3479229dbdc2561dfedd7f50bc3273a6b85173c45698473550d9
Delta from previous tested image SHA256
034be7aad8815f4898f0f6beab5cbe0fd0ef35c412d9bb87ce8457cd86f532d0.

## Physical bench

Original five slots and exact spans verified. Candidate flash
verified. Baseline, held, restored all identical:
ctrl=00000001 active=00000000 modem=00000000 sleep=00000000
state=00802000. Three independent runtime observations identical:
clock_en=1 reset_en=0 transition_en=0 backup_state=1
pau_exclusion=not_established link_head=not_observed.
S31_PAU_CONTROL_OBSERVATION_PASS.
This establishes sampled disabled PMU transition policies, not
that PAU cannot run via software/MAC/ETM or be re-armed.

Existing restricted access, six MMIO claims, two masked IRQs,
analog held observation, 75 SAR checks, LP and analog clock
runtime audits, suspend veto and clean detach/rebind refusal PASS.
Both HP harts remain online. calls=0. No screened kernel faults.
Candidate rc0. Both exact erase spans and all original five slots
restored and verified; original runtime reset PASS; UART_FREE;
FINAL_STATUS=0. No vendor PHY or RF activity.
Private Orion s31-prepared-pau-audit-20261129; replicated
summary with verified manifest in linvora-dev prepared-pau-audit-01.
Archive SHA256:
d3adc19ad86fc590c6266af06ec3e0df504502e64bbbd2dff24120b8e39a0a31.

## Boot provenance and next gate

Original manifest pins U-Boot 7c053400864fbe0e8479a5ab6cebfa57441e906c
and OpenSBI 0940d8a5834d02b93e2be0e60ef6505767862875.
Exact original FIT SHA256 89434b08fc88f65a66539bae8e41e7bb884bf77667b0f2fe6b5c1f8009fbe818.
Extracted U-Boot payload SHA256 bea0c4b1020bb951a2f141535166655267c1b186cdfdcda8e10a3070b4080646
matches board-20261124 build u-boot-nodtb.bin.
Extracted OpenSBI SHA256 0e179f805a5272b5d3d3bbdb1fb81a79a564a5fc4b3dcb4a4f17715c8b5009fa
differs from both older local fw_dynamic.bin (3599e954...).
Do not identify those older ELFs as the executed OpenSBI.
Reviewed board SPL source at pinned commit: watchdog, cache/MMU,
PSRAM, flash and clock initialization; no explicit PAU/LP_SYS
handoff found in inspected board/platform paths. ROM and generic
firmware execution remain unqualified. APM permissions alone do
not prove a live LP_SYS aperture.

Next: locate matching OpenSBI build/disassembly, trace LP_SYS
access prerequisites and retention link ownership; do not follow
unknown link pointers. Establish documented inhibit/drain or a
controlled boot-time handoff that excludes re-arm paths, LP and
SAR competitors before runtime PREPARED hold. No PAU reset or
clock gate writes without ownership and drain proof.
