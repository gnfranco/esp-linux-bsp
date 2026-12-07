# D76 — receiving reference lifecycle observation (2026-12-07 UTC)

Baseline native kernel 9be0386b6a0b6a9f6425bf0584f366f9fd0ad1ec;
BSP e911c92ba5ed2f670a2d712b17132f1571e2b93c. D75-B2 physically
qualified exact scoped BB_CFG bit1 0→2→0 with valid zero MPDU,
unchanged DMA and full restore. Still no native beacon, LOCK_UNKNOWN.

## Question and design

Do the remaining bits of the IDF WIFI_BB_CFG word 0x10003802
appear during promiscuous-enable/receive, or earlier? Directed
Codex audit (private hash 71aa6e1175eea65cb85c49ee15df4b9da01142f61c068ec0ac565b1139117704)
did not establish per-bit semantic, reached writer or causal RX
effect for residual 0x10003800, so no Linux write. The same guarded
S31 pair was added immediately before esp_wifi_set_promiscuous(true),
after channel setup. Two new aligned reads only; pre/post existing
bridge_guard exact CLK1 0038e7ff, modem reset zero, live RF. No read
on pre-guard refusal, keep 400 ms RX window and D75 live pair after
first accepted beacon and before second. Source under
[d76/reference](d76/reference/README.md). No new configuration MMIO,
association, active scan, probe request or deliberate TX; SDK startup
and calibration can emit RF, independent monitor is not a no-TX proof.

## Linvora-dev QA and provenance

Codex preparation completed rc=0; D75 4 and D76 6 parser groups
pass; verified existing vector and validation sources identical.
Incremental ninja -j3 pinned S31 ESP-IDF SDK
08e0d30a74ad0bfd5a34933142b80f45619ee410 passed, original reference
source restored. Bootloader, partition table and flash arguments
unchanged. ELF and firmware private; no proprietary library or raw
disassembly published.

| Artifact | SHA256 |
|---|---|
| reference.c | de2a1207b1e6da370cb64c142d04742d8714fb03b0b4df8bb484ce198a1cb640 |
| validate-d76.py | 4fc108f5c5e6b170989d70119168c6c27ae4af9f56d1fb21471311c00f692d2f |
| test-validate-d76.py | 810350d0b4036401bc323658bb6d45caeb2768bbcc86cd0966a8dcdc530ad0ad |
| ELF | 0e31249e9dc215acb06d8d708b0560dbafa9aba501337b7dd516dffe084c9c47 |
| app | 3c808eaa68b19176222bc1dcf5e86e4a3477cadd7a763cc43ae9c37f8b05c949 |
| delta over D75 app | a4c7371b09a2b56f65bbe03e16f18f1dc405bd54f84163760e704d6de5eaed44 |
| corrected transport package | 4695f2e31e0504bac1d5be5beb52b4c0035821c54f6829fbc9bdc4eb14bf5291 |
| full candidate flash | 00c088c24a86f31848cdabbf2414bab193a326ec23075515f77cbd106761e6b1 |

Initial transport script accidentally used the new app hash for the
old app assertion; W510 refused before flash. Corrected exact old
hash, locally exercised the independent delta reconstruction, then
W510 reconstructed and compared every span and full candidate against
Linvora manifest. No image or driver change. W510 used only light
staging and qualified physical bench scripts; shutdown/sleep inhibitor.

## Physical result: D76 strict comparison inconclusive

Original full digest verified before programming, candidate full
digest PASS, and post-capture candidate no persistent change.
D68C_BEACON_RX_PASS count=1, D68C_VECTOR_PASS LOCK_UNKNOWN,
D68C_REFERENCE_PASS, D70_IDF_ROUTE_PASS 00000001/00000001/00000001.
One accepted beacon time 391896 us, RX 357696..757696 us,
four metadata rejections, zero other management frames, no
saturation, timing/vector/channel flags valid.

| Read | Time (us) | Pair |
|---|---:|---|
| PRE before enable | 355423..355444 | 10003802/10003802 |
| Live after first beacon | 394995..395014 | 10003802/10003802 |

Enable begin 355445 us; both pairs captured with pre/post guard
valid, exact CLK1 0038e7ff, zero reset. PRE pair finishes 1 us
before enable; live pair ~3.1 ms after accepted beacon 1. Second
and third accepted beacon timestamps 0. No strict D75/D76 PASS.
The raw stable PRE word is direct evidence of the programmed value
before promiscuous-enable in this run; the matched live pair is
partial evidence, not a qualified beacon-bracketed result.
Do not infer the missing beacon is due to the read or receiver
failure; do not enlarge the window or relax criteria after capture.
Independent replay on Linvora: original D68C/route PASS, D75/D76
rc=1 invalid/unqualified capture. No further identical trial:
pre-pair was reached; absent a distinct causal question it adds no
discriminating gain. No residual BB_CFG write.

Physical monitor 1062 external beacons, 0 packets dropped.
Full original 16 MiB digest
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
and runtime/fault screen restored, UART_FREE, monitor removed.
Exit 1/1 is strict diagnostic refusal, not failed flash restoration.
29/29 evidence files verified independently both hosts;
archive SHA256 989c8e521bca8135081431956d9939455845a1385fed038b1a242f96424b9aed.
W510 qualification-20261204/d76-reference-idf; Linvora
wifi-first-20261127/d75-lifecycle/d76-preparation/evidence.
Private capture and network details not published.

## D77 — directed feasibility audit: NO-GO

Codex CLI read-only audit rc=0, log hash
38f259c9c61e4e7e1c4c9ffd755f609a393e1afbfa9476d7197ac7e51a6c2226.
S31 MODEM_SYSCON_CLK_CONF1_REG 0x20109c14: IDF 0038e7ff
versus Linux 001be7ff, XOR 00230000.

| Bit | Named S31 field | IDF/Linux | Confirmed source role |
|---|---|---|---|
|21|CLK_FE_DAC_EN|1/0|shared PHY bring-up; Linux deliberately clears it before WIFIMAC|
|17|CLK_BTBB_EN|0/1|BT/I154 common BB calibration dependency|
|16|CLK_BT_APB_EN|0/1|shared calibration; callback also controls SEC_APB bit28 at 20109c04|

The pinned SDK modem_syscon_reg.h:438+, modem_clock_hal.c:146,
modem_clock_impl.c:16,133, esp_wifi/esp32s31/esp_adapter.c:641,
esp_phy/src/phy_init.c:324 and esp32s31/include/phy_init_deps.h:9
show first PHY ownership acquires shared PHY/calibration clocks
and requires CLK1 mask 0038e5ff before loading calibration.
Separate WIFI_CLOCK_DEPS omits all three differences. Both captures
enable FE ADC, Wi-Fi APB and WIFIMAC, BTMAC clear. Linux driver
clock sequence ~1121, owner/lease/clock/reset/TX guards ~5252,
~5657. These verify programmed state and sampled isolation,
not physical leaf-clock delivery or global RF silence.
No source-backed requirement specific to active Wi-Fi RX for any
differing gate. Do not enable FE_DAC, clear the calibration-owned
BT/SEC gates or copy the IDF clock word. Readback already exists;
repetition adds no useful discriminant. The audit identified no
distinct exact read-only RX lifecycle indicator beyond D66–D76
and D74 stats. Native software remains D75-B2; no new native trial.

**Next gate:** establish specific reached S31 lifecycle/clock-delivery
or BB receive-event evidence before any new native configuration or
probe. The stopping condition is lack of a safe causal discriminator,
not lack of user authorization. No upstream PR; no native beacon.
