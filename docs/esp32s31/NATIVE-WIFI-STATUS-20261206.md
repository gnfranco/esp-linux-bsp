# Native S31 Wi-Fi execution checkpoint — 2026-12-06

**Baseline execution handoff (read with current D74-B checkpoint below):** [D73 -> D74 (2026-12-07)](NATIVE-WIFI-HANDOFF-20261207-D73.md).

## Update: D94-B combined format/reload physical PASS, no native RX

Both edges and inverse physically verified, 1137 external beacons,
zero BRX and DMA changes, full original flash and runtime restored.
140 full regression markers and combined optimized/sanitized PASS.
D95: locate the failing PHY/BB/MAC boundary using a new
positive-controlled internal observable; no speculative policy writes.
[Report](../../experiments/s31-native-radio/wifi-rx-mac-combined-d94b.md).

## Update: D94-A Q3 audit NO-GO; D94-B combined RX experiment

D91 Q3 difference 2440 (bits 6,10,13) confirmed, individual semantics
and autonomous response isolation unproven. Codex read-only audit
rc=0. No q3 write authorized by this audit.
D94-B candidate combines previously qualified D92 and D93 changes
under a distinct opt-in profile, no policy/TX changes. Host focused
model and parsers passed; physical qualification pending.
[Report](../../experiments/s31-native-radio/wifi-rx-mac-policy-d94a.md).

## Update: D93 hardware beacon reload physical PASS, no native RX

D93 final CTRL 8805b000 and disable 0005b000 paired verification
passed in silicon. 1817 external beacons, BRX low10=0, no DMA
descriptor/buffer changes. Full flash and Linux restored, UART free.
138 full regression markers and five focused scenarios PASS.
D94: isolate policy differences, especially q3 residual clear mask
2440, qualify RX-only semantics before any new writes.
[Report](../../experiments/s31-native-radio/wifi-rx-mac-beacon-reload-d93.md).

## Update: D92 physical format-low experiment PASS, RX still absent

D92 exact set/restore on 20104098 (00280100/00280101/00280100)
verified in silicon; 1632 external beacons, no descriptor/buffer
writeback and BRX low10 zero. Model optimized and ASan/UBSan 136
markers, no prior missing; build PASS. Full original flash/runtime
restored. Isolated format low byte alone insufficient.
D93: isolate CTRL bit27 hardware beacon reload at final RX edge,
clear with disable; exact expected words and guards, no TX/policy.
[Report](../../experiments/s31-native-radio/wifi-rx-mac-format-d92.md).

## Update: D91-B physical receiving reference PASS — 2026-12-10 BRT

Third run after USB hub power supply replacement passed, 3 valid
ESP-IDF beacons, 574 external beacons, 14/14 guarded MAC pairs,
D68C/D70/D82/D91 validators PASS. Original full flash/runtime/UART
restored, launch/bench 0; independent validator replay after reboot
PASS. Native Linux RX still unvalidated. CTRL reload bit27, format
low byte/bit27 and context policy differences confirmed against
historical native values. q3 alone changes across reference
promiscuous edge. D92: isolate source-backed RX-only delta with
existing TX isolation and inverse. No mixed policy or opaque table
writes. USB enumeration changed after reboot; derive from by-id.
[Report](../../experiments/s31-native-radio/wifi-rx-mac-startup-d91b.md).

## Update: D91-A source differential complete — 2026-12-09 UTC

D91-A read-only audit rc=0. Reference reload CTRL bit27, RX format
and additional MAC startup policy/table programming differ. Physical
receiving-state readback missing; no causal claim or write GO.
Next D91-B: prepare bounded reference-only MAC vector with existing
passive frame and power/clock guards, compare to D90-C evidence.
No bench access; retain OpenSBI baseline, separate reset homologation.
[Report](../../experiments/s31-native-radio/wifi-rx-mac-startup-d91a.md).

## Update: D90-C DMA capacity-only geometry diagnostic PASS, RX unvalidated — 2026-12-09 UTC

Linux `bafee86b626ce5b9d086d8270e1dcddd495d25ee`.
Default-off D90-C advertises 1700 size/length (0x81a906a4),
preserving 2216 stride, all four backing buffers and RF/MMIO
path. QA 128/128 prior markers plus four D90-C markers;
optimized/sanitized, focused tests and incremental XIP PASS.
Independent publication audit rc=0; nested callback gaps remain.
Physical four descriptors/prefixes/tails unchanged, NEXT/LAST/EVENT,
MPDU, BRX zero; 200000 us hold, 426426 us elapsed. 2984 external
beacons, zero monitor drops, original 16 MiB and runtime restored,
UART free, final/launch 0. Evidence 25/25 hashes verified on W510.
Capacity-only insufficient; no native beacon. Do not replay.
Next D91: source differential for omitted MAC RX startup/filter
and reload setup, in parallel with early BB lifecycle prerequisites.
No speculative writes, no upstream PR.
[Report](../../experiments/s31-native-radio/wifi-rx-dma-capacity-d90c.md).

## Update: D90-A/B integrated lifecycle and DMA capacity differential — 2026-12-09 UTC

Codex D90-A rc=0, pinned receiving D82 ELF and matched ECO0 ROM;
independent exact callsite review. Cold bootstrap already calls
phy_reg_init (including BB_CFG OR800, then bit28 and bit1 pulse)
before AGC OR3800 and calibrated gain; repeats init after gain.
Native late bit1-only edge differs. Early BB/MAC gate/reset
NO-GO: prior BB state, reset-domain/inverse and transient TX
isolation unresolved. [D90-A report](../../experiments/s31-native-radio/wifi-rx-integrated-lifecycle-d90a.md).

D90-B focused Codex timeout 124, findings independently verified.
D82 receiving UART reports static RX buffer size 1700; ELF
CSI-off configuration, pp_attach default and final allocator
postpass establish source-derived 1700 size/length, 1704 allocation;
native advertises 2216 (intermediate CSI-on allocation).
mac_rxbuf_init publishes base directly; remaining indirect paths
not fully closed. No direct physical descriptor readback or
causality proof. Prioritize default-off capacity-only implementation
gate: preserve 2216 backing stride, pointers, all RF/MMIO/ownership/
rollback, verify exact guard and parser propagation before physical GO.
[D90-B report](../../experiments/s31-native-radio/wifi-rx-dma-capacity-d90b.md).
Kernel 14e3401056b7b unchanged, no new bench/flash, D88 last
qualification, no native beacon, no upstream PR.

## Update: D89-A MAC DMA access source gate NO-GO — 2026-12-08 UTC

Source-only audit, timeout 124; independent verification of
pinned SDK headers, TRM and OpenSBI source. Boot source already
intends broad SRAM APM grants; application-time Wi-Fi master
route/access not established. HP_MEM_APM has six RO exception
status/info tuples and separate WT clears; specific Wi-Fi path,
clock, access, retention and ownership not qualified. Do not
change permissions or attempt speculative MMIO. No bench access;
D88 remains last physical qualification. No native beacon.
[Report](../../experiments/s31-native-radio/wifi-rx-dma-access-d89a.md).

## Update: D88 full-span passive RX DMA observer diagnostic PASS — 2026-12-08 UTC

Linux `14e3401056b7b9be0332a72f280b6a3699ce7dd5`.
The historical DMA sample covered only 128/2216 bytes per buffer.
D88 counts nonzero bytes at all remaining 2088 offsets per buffer
at the three existing samples; no new MMIO/DT/RF configuration.
Codex source/implementation timeouts 124; exact extracted tests,
focused models/parsers, 128/128 previous model markers,
strict checkpatch and incremental XIP build independently PASS.
Physical: four tail triples 0/0/0; all descriptors and prefixes
unchanged, NEXT/LAST/EVENT, MPDU and BRX zero. 424840 us effective
window, D75/D73/D72/D71/FE/analog inverse pass. 1538 external
beacons, zero monitor drops, complete original flash digest and
runtime restored, UART free, launch/final 0. 25/25 evidence hashes
verified both hosts, independently replayed.
[Report and source/test links](../../experiments/s31-native-radio/wifi-rx-dma-full-span-d88.md).
No native beacon. Do not repeat unchanged RF tests; next source
gate: effective MAC DMA bus permission/ownership or safe PHY
lifecycle prerequisite. No upstream PR.

## Update: D87-A reference startup trace safety NO-GO — 2026-12-08 UTC

Two directed Codex audits rc=0. Candidate witness
2f827844–2f827848 identifies known bit28 store CPU0 before
first promiscuous enable; cannot observe bus value/inverse.
Pinned D82 setup lacks proven bounded SDK returns; software
timer and ISR may be delayed by interrupt masking. Existing
watchdogs do not own TRACE OFF. Nonloop containment and
external reset are not a firm local deadline. TRM 1.8.4
OFF/Debug Module trigger and pinned ETM sources do not
establish an independent timer stop. No D87 board access.
[Report](../../experiments/s31-native-radio/wifi-trace-reference-deadline-d87a.md).
D86-D range witness stands; no native beacon or upstream PR.

## Update: D86-D range-start witness supported / strict whole stream FAIL — 2026-12-08 UTC

Same D86-C probe/linked PCs, range comparator iaddr
4000a1ec–4000a1f4, P>= / S<= / P&&S, notify off.
Codex rc=0 and 9/9 host groups, incremental IDF build PASS.
Physical 48 bytes, cold guards and exact TRACE0/1/root
rollback PASS. Independent strict replay rc=1; anchor
prefix inspector confirms index-1 sync PC 4000a1ec
(exact first allowed, prior unfiltered PC 4000a1e4).
D86D PARTIAL RANGE_START_SUPPORTED; 21-byte suffix opaque,
not complete trace decoder or live Wi-Fi qualification.
700 external beacons, 0 monitor kernel drops. Original
full flash/runtime restored, UART free, 34/34 evidence
hashes verified both hosts. Conditional D87 target ROM
2f827844–2f827848, bit28 store execution before promisc;
firm startup stop/deadline audit pending, no RF writes.
[Report](../../experiments/s31-native-radio/wifi-trace-range-d86d.md).
Kernel 49a9d9cbd178 unchanged; no native beacon/upstream PR.

## Update: D86-C unfiltered instruction-PC delivery demonstrated / strict full trace FAIL — 2026-12-08 UTC

Dedicated cold no-Wi-Fi image, Codex rc=0, incremental IDF
build and 8 host test groups PASS. Five-instruction assembly
window, filter=0 always match. Physical 48-byte capture,
root 0 -> 3 -> 0, TRACE0/1 defaults restored, idle/raw=0,
canaries and tail valid. Strict parser rc=1; independent
S31 TRM §1.5.5 anchor-boundary partial inspection confirms
index 1 sync PC 4000a1e4, exact first instruction after ON.
Format 2, support ordering and trailing zero fill unresolved;
not a complete trace qualification. 820 external beacons,
zero kernel drops; full 16MiB flash/runtime restored,
UART free, 34/34 evidence hashes verified both hosts.
Next discriminator: linked byte-address range filter excluding
the first unfiltered PC, no new modem writes.
[Report](../../experiments/s31-native-radio/wifi-trace-unfiltered-d86c.md).
Kernel 49a9d9cbd178 unchanged; no native beacon or upstream PR.

## Update: D86-B cold TRACE0 physical transport PASS / PC semantics FAIL — 2026-12-08 UTC

Dedicated non-Wi-Fi cold app: Codex focused review rc=0;
incremental IDF build and 4/4 synthetic parser groups PASS.
Hardware root 0 -> 3 -> 0, TRACE0/1 PRE/POST reset defaults,
32-byte cursor advance in guarded TCM, idle empty, raw=0.
Strict parser rejected initial zero bytes; no confirmed match PC.
Post-capture audit rc=0: anchor-width zeros, support-shaped
record, undocumented trailing padding; do not relax parser.
820 external beacons, zero kernel monitor drops. Full 16MiB
flash and runtime restored; UART free; 34/34 evidence hashes
verified on both hosts; independent replay rc=1. Next discriminator:
short bounded unfiltered instruction window, no modem writes.
[Report](../../experiments/s31-native-radio/wifi-trace-cold-qualification-d86.md).
Kernel 49a9d9cbd178 unchanged; no native beacon or upstream PR.

## Update: D86-A trace source contract / host parser PASS — 2026-12-08 UTC

Official S31 TRM v0.2: MEM_MONITOR logs RAM writes only;
BUS_MONITOR peripheral region watch is IRQ/context, not
ordered data trace. TRACE0/1 implement PC-filtered nonstall
instruction trace to SRAM, not MMIO values. Pinned SDK
headers present but S31 trace driver/caps absent.
Directed broad Codex audit timed out (124), independently
checked TRM/headers; focused preflight rc=0 and four host
parser test groups PASS (synthetic only). Abort-only app
not flashed. Arbitrary live trace programming NO-GO;
cold-boot isolated qualification under focused review.
[Report and host source](../../experiments/s31-native-radio/wifi-trace-observability-d86.md).
Kernel 49a9d9cbd178 unchanged; no new MMIO, physical
capture, native beacon or upstream PR.

## Update: D85 MAC/BB enable bit28 source PASS / native write NO-GO — 2026-12-08 UTC

Directed offline Codex audit rc=0, pinned receiving ELF
and archived ECO0 ROM verified, 3 physical ranges matched.
Named phy_mac_enable_bb 2f8013d0 -> 2f827836, 42-byte
archive leaf sets 20109c18 bit28, clears/sets bit1 by fresh RMW.
phy_reg_init tail after 11 calls, cold init before AGC OR3800;
three linked tracking callers after gain/channel/calibration.
Ordinary Wi-Fi bit1 gate/retention/RF close preserve bit28;
no explicit bit28 clear, no proven late isolated bit28 set
with 3800 clear, TX guard sufficiency or safe inverse.
NO-GO new MMIO or native test. Non-halting address-filtered
reference write trace could establish lifecycle if qualified;
no facility established, no repetitive snapshot.
[Report](../../experiments/s31-native-radio/wifi-mac-bb-enable-bit28-d85.md).
Kernel 49a9d9cbd178 unchanged, original runtime restored,
UART free; no native beacon, no speculative RF/AGC/clock
writes, no upstream PR.

## Update: D84 calibration provenance / RX saturation live access NO-GO — 2026-12-08 UTC

Directed offline Codex audit rc=0; pinned SDK/reference and
archived ECO0 ROM hashes, 3 physical ranges matched.
Official NVS record 1904 bytes opaque, checked version/MAC/size;
linked 508-byte recovery vs ROM 436-byte recovery, no portable
native coefficient contract. D82 storage disabled (FULL);
calibration can use loopback/tone even on recovery lifecycle.
Orthogonal candidate 201008d0[21:20] consumed by saturation
check and IQ estimator in calibration; normal-RX update,
read side-effect and owner/clock/power contract unqualified.
NO-GO import/reuse or live saturation read, no new MMIO/flash.
[Report](../../experiments/s31-native-radio/wifi-calibration-provenance-rx-saturation-d84.md).
Kernel 49a9d9cbd178 unchanged; no native beacon or upstream PR.

## Update: D83 gain generator host model PASS / native writes NO-GO — 2026-12-08 UTC

Directed Codex audit rc=0; reused local Orion ECO0 ROM archive,
manifest hash matched and 3 physical ranges matched byte-for-byte.
Generator dispatch 2f8014e0 -> 2f826814, 312-byte archived body,
only caller arrays and encoding lookup on diagnostics-off path.
Host-only independent model with synthetic data, 11 test groups
PASS incl. transition, packing, sentinel and invalid capacity.
Writer requires independent S31 segment/RF lookup input and
calibrated DC/IQ coefficients, PBUS/power/RX/TX lifecycle.
No documented safe native writer contract or coefficient provenance.
NO-GO native gain writes or copying 75/71; no new MMIO/flash.
[Report and synthetic model](../../experiments/s31-native-radio/wifi-rx-gain-generator-contract-d83.md).
Kernel 49a9d9cbd178 unchanged. Next source-backed calibration
provenance or orthogonal discriminant; no repeated DMA-zero trial,
no speculative analog controls, no native beacon, no upstream PR.

## Update: D82-C receiving RX gain lifecycle PASS — 2026-12-08 UTC

Nine focused parser groups and pinned incremental IDF build PASS.
ELF exact named 508-byte DRAM symbol, read function 3 byte loads
plus aligned word bit9, twice per sample; no extra MMIO.
PRE 391577..391588 us, LIVE 484998..485005 us; first/second
accepted beacons 478621/678833, exact 400ms RX window; both pairs
stable +0x120/+0x121=75/71, bit9=1, default_match=1.
D82GAIN_PASS sampled_agreement, generation marker may be retained,
lower_index_nonbootstrap. Reference tuple differs from native
79/79, not gain memory, calibrated RX or causality proof.
Independent monitor 1010 external beacons, zero drops; original
full 16MiB digest/runtime restored and UART free, exit 0/0.
29/29 evidence files both hosts, independent D68/D70/D82 replay PASS;
archive d1a67ee2bacab4e4417bc4f66635e2898076588ee68ed72a4934b3e4a2f1157e.
[Report and source](../../experiments/s31-native-radio/wifi-rx-gain-lifecycle-reference-d82.md).
D83 gain-generation and writer contract audit; no native index
copy, speculative configuration or upstream PR. Kernel
49a9d9cbd178 unchanged. No native beacon or RFPLL lock proof.

## Update: D82-A gain-index ROM source PASS / D82-B RAM feasibility GO — 2026-12-08 UTC

Single exact D81 JAL caller 2f823f10 word 1c9030ef to 2f8278d8,
128/128 paired words, seven parser groups, same boot/runtime,
no flash/peripheral access, UART free. 7/7 private evidence files
both hosts, archive
a75012e497d31bc530603b6aec0be02d08db610527ea6f35d75c5e01adf09b2d.
216-byte leaf maps live +289/+288 to 2010713c/20107094/
2010702c/201008bc, native fixed 79/79 bootstrap. Source-proven
dependency, not functional AGC or calibrated gain.
D82-B Codex rc=0: correction D81 branch is RAM phy_param+0xa4[9],
not FE 20100434[9]. GO paired bounded RAM observation PRE and
beacon-bracketed LIVE in receiving IDF only, no extra MMIO.
Generation marker may be retained, no fresh calibration or
gain-memory proof, no copying to Linux.
[Report and source](../../experiments/s31-native-radio/wifi-phy-gain-index-consumer-d82.md).
Reference implementation pending; kernel 49a9d9cbd178 unchanged,
no native beacon, no speculative configuration or upstream PR.

## Update: D81 PHY/BB initialization source PASS / new MMIO NO-GO — 2026-12-08 UTC

D81-A/C directed Codex audits rc=0; D81-B bounded source-only
physical recovery on original Linux ECO0, 2/2 dispatch entries,
256/256 paired words, same boot and runtime, UART free, no flash
or peripheral access. 5 parser groups and independent replay PASS.
7/7 private evidence files verified both hosts; archive
22cfc043ac3096759730bbe9affa33be34fed0c5977f85078b35ccdcfe7dcb68.
phy_bb_agc_reg_update leaf 166 bytes, 14/15 stores already native;
exact omitted 20109c18 OR 3800, writer now source-proven, RX/bit
function not established. D75 scoped bit1 only. phy_reg_init
82-byte wrapper, 11 calls and tail, passes RAM +289/+288 to
2f8278d8, missing callee body. Receiving ELF has subsequent
runtime RX-gain generation/programming, native fixed bootstrap.
Late-read/MMIO NO-GO, no repeated snapshot, no copied settings.
[Report, source and strict parser](../../experiments/s31-native-radio/wifi-phy-bb-init-gain-lifecycle-d81.md).
D82 focused feasibility: bounded RAM lifecycle observation in
receiving IDF, and/or resolve single parameter consumer 2f8278d8.
Kernel remains 49a9d9cbd178; no native beacon, no LOCK proof,
no upstream PR.

## Update: D80 MAC modem-power init field NO-GO — 2026-12-08 UTC

D80 directed read-only Codex audit rc=0; MODEM_PWR_BASE+0x83c
word 2010d83c owns TBTT auto-period and wakeup-protect fields;
ROM ic_mac_init [20:17]=4, exact field name/semantic unknown.
No proven active RX dependency, CPU access clock/power/isolation/
reset, Wi-Fi PM owner or standalone read side-effect contract.
After re-init 4 cannot distinguish retention from known rewrite.
NO-GO physical read or write; CCA remains NO-GO. No new flash/MMIO.
[Detailed audit](../../experiments/s31-native-radio/wifi-mac-modem-power-init-field-d80.md).
Kernel D78-B 49a9d9cbd178, original platform restored and UART free;
no native beacon. Pursue only a source-backed discriminant with
complete safe access contract; no repetitive snapshots, no speculative
analog/clock/AGC/PBUS/tracking, no upstream PR.

## Update: D79 source-backed CCA lifecycle NO-GO / ROM source PASS — 2026-12-08 UTC

D79-A/B Codex audits rc=0: CCA pair 20107c5c/60 and separate
control 20107c58 have explicit S31 ROM accessors, no confirmed
ordinary RX arm, update/read side effect, bit27/reset/retention
contract; no passive physical sampler GO. D79-C source-only
original Linux probe, 2/2 dispatches, 256/256 paired words,
105 overlapping words same; five parser groups and independent
replay PASS. No flash write, same boot ID/runtime, UART free.
7/7 private evidence files both hosts, archive
23c75497fc2ca604fb4f99c18868af872b4afecaeaf1215db170cda993760664.
ic_mac_init 2f82c294..2f82c2f0 leaf, ic_mac_deinit
2f82c2f0..2f82c396; no direct access to CCA words. Two unresolved
deinit ROM callbacks. New exact init RMW at 2010d83c[20:17]=4,
not established RX dependent; D80 read-only ownership/safety audit.
[Report, source and strict parser](../../experiments/s31-native-radio/wifi-rx-cca-lifecycle-d79.md).
Kernel remains D78-B 49a9d9cbd178. No native beacon, no speculative
configuration writes, no upstream PR.

## Update: D78-B native paired BRX/MPDU valid, zero inconclusive — 2026-12-08 UTC

Kernel [49a9d9cbd178](https://github.com/gnfranco/linux/commit/49a9d9cbd17852ac7d29ef232bf55ef32a74cacf).
Default-off D75 prerequisite, separate BRX resource, one ordered
read per stat, cutoff and lease checked between, no new configuration
writes. Full QA: 128 model markers retaining 126 baseline; optimized
and ASan/UBSan, focused parser/guard and 3 mutations rejected; final
Codex review closure GO, checkpatch 0/0/0, incremental XIP PASS.
Physical D75 0/2/0, fresh RC_SLOW 262/262/263/263/262, one MPDU=0 and
one BRX=0, both read/valid/pre/post=1, fixed cutoff and complete inverse;
420993 us elapsed, DMA no changes, LOCK_UNKNOWN, RX=UNVALIDATED.
D78_BRX_INCONCLUSIVE low10=0 RX=UNVALIDATED. Zero not preamble proof.
1589 independent beacons, zero monitor kernel drops. Original flash
digest, runtime, UART and monitor restored, bench/launch 0/0.
28/28 evidence entries verified both hosts; independent replay exact.
Archive f4baff6ba37d5cc736f1da4f54353500b58009b22315586c1b8c696cda09d657.
[Report, hashes and source](../../experiments/s31-native-radio/wifi-runtime-worker-brx-d78.md).
D79 directed offline earlier PHY/BB discriminator audit; no repeat,
no speculative MMIO, no upstream PR. No native beacon yet.

## Update: D78-A BRX_ERR isolated reference PASS — 2026-12-08 UTC

Directed S31 audit selected 20104314 low10 BRX_ERR. Incremental pinned
IDF and 5 parser groups PASS. Physical raw word 00000008 exactly equals
SDK BRX=8, MPDU=11; four actual validated beacons, three after reader,
exact clock/reset/RF guards, 51/51 PHY and route PASS, 400 ms.
D78BRX_S31_BRX_ERR_RAW_BEFORE_SDK_PASS RX_AFTER=OBSERVED LOCK_UNKNOWN.
931 external monitor beacons, zero kernel drops; candidate post-digest,
original full flash and runtime restored, UART/monitor cleanup, exit 0/0.
29/29 evidence files and independent replay verified both hosts.
Archive 24a191c42d67fd6bee39e5cf4f9175945a43bd4e1f4d7fdd3926d99168b953c5.
[Report/source](../../experiments/s31-native-radio/wifi-rx-brx-error-d78.md).
D78-B conditional design audit GO same existing D75 late guard with
separate 4-byte claim and one BRX read after MPDU, cutoff/lease recheck.
No new configuration write; implementation and full QA pending.
Not preamble/packet proof, zero inconclusive, no native beacon.

## Update: D76 reference partial / D77 clock feasibility NO-GO — 2026-12-07 UTC

D76 incremental IDF build and 4+6 parser groups PASS. Guarded pair
20109c18=10003802/10003802 at 355423..355444 us, before enable
355445 us; live pair same at 394995..395014 us after accepted beacon
391896 us. Valid PHY/route/clock guards, one accepted beacon;
second absent, strict D75/D76 comparison refused. No residual writes,
no repeat without new discriminant. 1062 external beacons, zero
monitor drops; candidate post-digest, original 16 MiB digest,
original runtime, UART/monitor cleanup PASS. Exit 1/1 diagnostic
refusal. 29/29 evidence files verified both hosts; independent replay
D68C/route PASS, D75/D76 rejected.
Archive 989c8e521bca8135081431956d9939455845a1385fed038b1a242f96424b9aed.
Codex D77 audit rc=0: exact CLK1 differences FE_DAC21/BTBB17/BT_APB16;
shared PHY bring-up/calibration, no verified active Wi-Fi RX-only
requirement. NO-GO clocks or residual bit copy. No additional exact
safe discriminator established; pursue source-backed lifecycle or
physical clock/event observability, no speculative MMIO or tracking.
[Report and source](../../experiments/s31-native-radio/wifi-rx-lifecycle-pre-promisc-d76.md).
Kernel remains D75-B2, no native beacon or RFPLL lock, no upstream PR.

## Update: D75-B2 qualified scoped BB trial — 2026-12-07 UTC

Kernel [9be0386b6a0b](https://github.com/gnfranco/linux/commit/9be0386b6a0b6a9f6425bf0584f366f9fd0ad1ec).
Scoped nested guards corrected; 126/126 markers, strict checkpatch,
focused negative/mutation tests and incremental XIP PASS. First B2
PRE fresh TIMG0 refusal, no RX reached, original restored; one identical
retry reached RX and passed: D75 exact 0→2→0; MAC enable/disable verified;
TIMG0 PRE 262/263/264/264/262; effective 414798 us; MPDU 0, DMA unchanged;
1543 external beacons, zero monitor drops. Full original 16 MiB digest,
runtime, UART and monitor cleanup, exit 0/0 PASS. 27/27 files verified
both hosts; independent replay D75_BB_RX_MODE_DIAGNOSTIC_PASS.
Evidence SHA256 471537dd1120c4797a1e530f5e9e71aba5b237dd4f1ae57ab5c5a5d1a1b64719.
[Full report](../../experiments/s31-native-radio/wifi-rx-default-mode-d75.md).
No native beacon; LOCK_UNKNOWN, RX=UNVALIDATED. No upstream PR.
D76 GO read-only pre-promiscuous IDF WIFI_BB_CFG pair; residual
0x10003800 has no proven S31 bit semantics or causal effect: NO-GO write.
Private prepared source plus 4+6 parser test groups PASS; pending build
and qualified reference before reconsidering any native change.

## Update: D75-B1 guarded native SET, fail-stop — 2026-12-07 UTC

Exact BB_CFG 0/0 → 2/2 readback on physical S31; post-SET
guard refused, MAC RX never enabled, MPDU never read.
RESTORE guard refused before store; reset-required pinned fail-stop.
D71/72/73 SET verified. 1806 external beacons, zero monitor drops.
Full original 16 MiB digest, runtime, UART and monitor restored,
exit 1/1 for diagnostic refusal (not restore failure). 27/27
manifest entries verified both hosts; independent fail-stop replay.
Evidence SHA256 bcb85f192c18bd8029a261d184103cc4953b70c5babdb2506f2ae83510079d9e.
Full 124 software markers passed but transitive D75 guard path
not tested. Read-only Codex audit found legacy double-zero predicates
in PBUS context and direct/indirect frequency checks in nested RX
guard. D75-B2 must propagate exact scoped endpoint through the
entire call chain, keeping all legacy zero and analog/TX/lease
guards. Integration model must exercise real nested functions.
B1 code remains unpublished/unqualified, private checkpoint retained.
[Report](../../experiments/s31-native-radio/wifi-rx-default-mode-d75.md).
No native beacon, LOCK_UNKNOWN, no upstream PR.

## Update: D75-A receiving reference confirms default RX mode — 2026-12-07 UTC

D75_REFERENCE_PASS WIFI_BB_CFG=0x10003802 BIT1=SET LOCK_UNKNOWN.
Two real accepted channel-7 beacons bracket a stable 22 us read pair;
strict pre/post RF/clock/reset guards, 51/51 PHY words, route 1.
Linux D74 live MPDU guard sampled that whole word zero.
This establishes a configuration difference with same-S31 ROM
semantics, not causality. Four parser test groups and incremental IDF
build passed. 1023 external beacons, 0 monitor drops, full original
16 MiB digest, runtime, UART, monitor and exit 0/0 all PASS.
26/26 manifest items on both hosts, independent reference replay PASS.
Evidence SHA256 f82891e8123e8b685571b2fb089d36f33de82589d5133da3f282dc0ab32c077a.
[Report and source](../../experiments/s31-native-radio/wifi-rx-default-mode-d75.md).
GO D75-B default-off single-bit 0→2→0 under scoped guard/rollback;
NO write of unrelated 0x10003800. Kernel baseline D74 not yet changed
or physically qualified. No native beacon, no upstream PR.

## Update: D75-A physical S31 default RX-mode source — 2026-12-07 UTC

D75_ROM_SOURCE_PASS: original running Linux, O_RDONLY mask-ROM
only, 33/33 double-read matching words, ECO0, unchanged boot ID,
original runtime and UART_FREE, no flash writes. The S31 documented
`phy_wifi_enable_set()` implementation controls only bit 1
(mask 00000002) of MODEM_SYSCON_WIFI_BB_CFG_REG 20109c18, preserving
all other bits. Native D74 guards require that full word zero.
This is a new concrete lifecycle candidate, not native RX proof.
Reference bit1 during real passive beacons still pending; no native
change until correlation and scoped inverse/guard review. COEX
selector causal evidence not established; no repeated COEX trial.
Private archive SHA256
d4fd0d67a9b4da354aa79b4a6e9171bc5119f500b255966f6b17bbb35b5803e9,
6 manifest items verified both hosts. [D75 source report](../../experiments/s31-native-radio/wifi-rx-default-mode-d75.md).
Kernel still D74; LOCK_UNKNOWN; no native frame or upstream PR.

## Update: D74-B native guarded observation physically PASS — 2026-12-07 UTC

Kernel 3d87531ecb637ccb383c7c7fe49a6de1e84684f3.
D74 observer default-off, only D73 opt-in, two aligned reads
2010430c after valid POST_RX/POST_WINDOW, no new config writes.
Both valid: word 00000000 low16=0, guard pre/post=1.
D74_MPDU_OBSERVER_DIAGNOSTIC_PASS MAC_STAT=FLAT early=0 late=0
interpretation=INCONCLUSIVE. D73 PASS, 120 legacy model markers + 2
D74, 36 fault scenarios, parser tests, checkpatch and RV32 XIP PASS.
Hold 200000 us, elapsed 920059 us, DMA controls/buffers unchanged,
no decoded native frame, LOCK_UNKNOWN. 2111 external beacons, zero
monitor drops. Full original restore/runtime/UART/monitor PASS,
exit 0/0; evidence SHA256
8ba03402fa9e009599cbcf455850932c50078cb5dc6b98b21212589532ee18d0,
27/27 entries verified both hosts and independent replay PASS.
[Native report](../../experiments/s31-native-radio/wifi-runtime-worker-mpdu-observe-d74.md).

Postmortem: NO-GO new MMIO probe, no inference of absent PHY RX from
flat count, no proven BB witness. GO audit feasible tracing of
existing S31 lifecycle operations at 20104308[0]/20104c00[16] in
receiving IDF (already-loaded/written values only, no speculative
changes). Exact software sequence not an established enable/reset
contract. Correlate lifecycle with decoded beacons; ROM paths not
covered remain unknown. No repeat of D74 without new discriminant.
Follow-up feasibility: NO-GO source-level trace of 20104308[0]:
the confirmed RMW is internal to proprietary S31 libpp at stop, not
proven before a beacon; both stats-clear functions discarded in exact
D74-A ELF. Startup hal_init writes zero to 20104c00 only in reviewed
path (ROM unknown). Public APIs do not expose loaded/written word.
No new physical test; API timeline alone would repeat prior evidence.
Seek a new safe S31 PHY/BB or reached lifecycle witness before
changing Linux. Audit SHA256
aab23b59616930ab4385285d3af5ccc346ad5473dabc4bb13590ba0f72191f11.
No upstream PR.

## Update: D74-A raw-first MPDU witness physically PASS — 2026-12-07 UTC

Distinct reference experiment: isolated 2010430c read after first
accepted beacon BEFORE any explicit SDK stats getter; then immediate
SDK getter and independently accepted subsequent beacon(s). No extra
MMIO writes, no stats enable/clear, same 400ms deadline. Actual
raw 00000021 low16=33, SDK MPDU=33, 4 validated beacons (3 after),
0 metadata rejections, exact clock/reset/RF guards, 51/51 PHY reads.
D74FIRST_S31_MPDU_RAW_BEFORE_SDK_PASS RX_AFTER=OBSERVED LOCK_UNKNOWN.
330 monitor beacons, zero kernel drops; full flash and original
runtime/UART/monitor restored; evidence SHA256
fc68c9abac9b5ad79fe50a864ecf35033bd05e9210d29116412080320d3ccd2c,
26/26 manifest entries verified independently; replay PASS.
[Raw-first report](../../experiments/s31-native-radio/wifi-rx-observability-d74-raw-first.md).

Reference empirical discriminant qualified. Proceed with guarded
default-off D74-B native observer on D73 under prior native readiness
audit, no configuration writes or new counter addresses. Rising
counter with unchanged DMA supports MAC activity; flat/fall/ceiling
inconclusive because native enable/lifecycle not proven. Not BB
preamble, RFPLL lock, or native beacon. No upstream PR.

## Update: D74-A S31 isolated MPDU word bridge — 2026-12-07 UTC

One aligned raw 32-bit read 2010430c was allowed only inside
the pinned ESP-IDF passive reference, bracketed by the validated
SDK getter calls. Clock/reset/RF guards passed and low16 agreed:
SDK A MPDU=2, raw word 0000006d (109), SDK B MPDU=109.
8-us isolated load, B followed 14 us later; both ESP_OK SDK
calls. Two accepted beacons, 51/51 PHY words valid. The second
accepted beacon was too late for proof of a later validated
callback within the unchanged 400ms window. Thus
D74BRIDGE_INCONCLUSIVE (exit 2), not a physical PASS or proof
of RX disturbance. No repeat or longer window; all original
flash and runtime/UART/monitor restore checks passed.
806 captured external beacons, zero kernel capture drops.
Evidence SHA256 f39607628f794c452ce7cd697b2c5fb8cf1c1eb33609d3f807ba9ab42ef8c981,
26/26 manifest entries verified on both devices; replay exit 2.
[Raw bridge report](../../experiments/s31-native-radio/wifi-rx-observability-d74-raw-bridge.md).

The conditional native readiness audit identified the worker
hook after valid POST_RX and POST_WINDOW, guarded exclusive
four-byte claim, runtime PREPARED generation, D73 clock/PMU/
RF/route/lease/deadline guards and existing rollback reserves.
Native CLK1 001be7ff and IDF 0038e7ff both have Wi-Fi APB/MAC bits
9/10 but other clock bits/lifecycle differ. A flat pair could never
prove no PHY detection without native statistics enable/behavior
proof. The absence of post-load validated reception blocks the
direct Linux trial; do not lower reference criterion. New source
contract or discriminating qualified method required. No kernel
changes, no native beacon, LOCK_UNKNOWN, no upstream PR.

## Update: D74-A dynamic MAC RX witness in pinned ESP-IDF — 2026-12-07 UTC

After prior direct-read NO-GO, Codex identified the S31 SDK private
statistics getter as a narrower reference-only path. One guarded
getter between two validated beacons (35 us, MPDU 121, RX_END 112)
passed; 815 monitor beacons, zero drops; evidence SHA256
b35979c646b40049e35f0620358bcbc28c1eeaf5c6a6e9752f75eab49a7a9a92.
Then one bounded two-getter trial: four validated beacons, 43 and
7 us calls, MPDU/RX_END both 6 -> 25; RX_DATASUC 4 -> 12.
D74PAIR_LIVE_MAC_STAT_CHANGE_PASS fields=mpdu,end, 886 monitor
beacons, zero drops. Both completed full original 16 MiB rollback
and runtime/UART/monitor checks. Each archive 26/26 manifest
entries verified independently. Pair SHA256
433a1badc1a3e7bef7e6c8a3e47d5a203e4d43c3f34efd226c2146762d6a37d2.
Same 400 ms reference window, no stats enable/clear, no added MMIO
configuration writes, native kernel and Linux window unchanged.
[Single-call report](../../experiments/s31-native-radio/wifi-rx-observability-d74-sdk-api.md);
[pair report](../../experiments/s31-native-radio/wifi-rx-observability-d74-sdk-pair.md).

This is dynamic MAC statistics evidence, not a BB-preamble or
RFPLL lock proof. A further Codex audit permits exactly one isolated
2010430c word load between two guarded SDK calls in reference-only
context, with strict low16 agreement and continued beacon RX.
Linux direct MMIO NO-GO pending independent guarded qualification.
No native beacon yet. No upstream PR.

## Update: D74-A source audit and physical ROM probe — 2026-12-07 UTC

Two Codex audits returned NO-GO for unqualified RX counter MMIO
reads, not for the entire project. S31 libpp.a maps rx_mpdu
2010430c[15:0], rx_end_cnt 2010438c[15:0], rx_datasuc
20104388[15:0], and BB-related errors 20104310/14/18[9:0].
Repeated getter loads and separate clear support intended
non-destructive behavior, but the normal promiscuous-RX whole-word
latch/side-effects, enable/reset/ownership, overflow and actual
increment boundary remain unproven. No sampler firmware built or
flashed. Private drafts must not be used until qualified.

New physical source probe (original Linux, RAM-only, O_RDONLY
mask-ROM, no peripheral reads or ROM invocation) matched 7 named
dispatch entries and 231/231 double-read code words on ECO0.
D74_ROM_SOURCE_PASS, same running boot ID, both harts, eth0, no
screened faults, UART_FREE, status 0. No flash write. The S31 ROM
bodies identify CCA count words 20107c5c[26:0]/20107c60[26:0],
status 20107c5c[27], and a separate explicit setup at 20107c58.
No evidence of autonomous passive-mode counting or packet detect.
Existing RSSI/noise formula independently corroborated; no
meaningful direct RX power routine safety proof. No native beacon,
LOCK_UNKNOWN.

Report and evidence: [D74-A](../../experiments/s31-native-radio/wifi-rx-observability-d74a.md).
Private evidence archive SHA256
14aa70fe2ff79335995cf63c82c5f6923fe6e88210323ccebc6047b961fc0c26,
7/7 manifest entries reverified on Linvora. D73 kernel unchanged.
Next gate: establish same-S31 whole-word read contract and
increment/reset/enable path for one MAC statistic or autonomous
BB CCA observation, then actual IDF passive-beacon correlation.
No speculative reads/writes; no D74-B until a qualified
discriminator; no upstream PR. W510 physical bench only,
Linvora all builds/QA.


## Update: D73 physically observed, independent replay PASS — 2026-12-07 UTC

Kernel c95c510c989b6018bc60100287aa27bb6bac1a99: default-off,
isolated COEX bit 1 at 2010f018 on verified D72 WIFIPWR and
D71 route. Separate COEX verified lease and uncertainty blockade,
exact paired endpoints with full ownership/deadline guards and
reversible single-bit writes. Same 4-second local window.

One physical attempt: route 0 -> 1, ordinary gate 4 -> 5 -> 7,
RX, verified disable, 7 -> 5 -> 4, route 1 -> 0, then FE inverse.
15/15 stable pairs; 51/51 D68 reads valid; LPCON gate 4/7/7
is the only change in the 17-word vector, LOCK_UNKNOWN. 15/15
TIMG0 valid with fresh activity in PRE, 263/262/263/262/262.
200000 us requested, 690716 us elapsed; zero DMA descriptor
or buffer modifications. 1665 independent channel-7 beacons,
0 capture drops. Original flash SHA-256 restored, restored runtime
PASS, UART_FREE.

Original automation FINAL_STATUS=1: two exact asynchronous MMC
driver latency warnings interleaved deferred records, and the
inherited parser rejected physical-line adjacency. D71 already
exhibited an MMC latency warning. The original trace is preserved
and the warning is not suppressed or claimed harmless to MMC.
The D73 host-only parser repair recognizes only the exact
timestamped unrelated printk for protocol record ordering;
unchanged silicon image/lease. All 27/27 evidence files verified
on W510 and Linvora; independent raw capture replay passed
D73_COEX_ON_WIFIPWR_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE.
Evidence SHA 3fe5ffe4213334f1a5901b675451675bd7d25f581b05056772eee520c93db853.
120 optimized/sanitized model markers, all focused cases, parsers,
strict checkpatch and RV32 XIP build PASS. No repeat merely to
change an automation exit code.
[D73 report](../../experiments/s31-native-radio/wifi-runtime-worker-coex-on-wifipwr-d73.md).

**Next D74:** the ordinary gate 7, route 1 and map 66660000 now
match IDF proven RX, with no native frame. Audit S31-specific
packet-detect/AGC/BB and BB-to-MAC/DMA visibility in actual IDF RX
to design a read-only discriminator; consider the separate COEX
LP selector 2010f008 (not sampled in the reference) and earlier
lifecycle only with evidence. Do not blindly copy IDF PMU/MPLL,
DAC or analog values. No proven RFPLL lock bit. No upstream PR,
build/QA on Linvora only, W510 bench only.

## Update: D72 complete on silicon — 2026-12-07 UTC

Kernel 98cd4a6a8c46c4699c9c1222906c466ef6abf949: default-off,
isolated WIFIPWR ordinary enable bit 0 (2010f018), after verified
D71 RC_SLOW route selection. Separate diagnostic correction
5cd10fe91f07001e0cae121856cc7d8636ebb104 retains the original
DT opt-in for SAR2 failure-only logging, no MMIO or timing change.
First physical attempt safely refused before either experimental
store: all five PRE periodic counts 263, valid but no movement,
stage=d71-pre, FE release/RX timestamps zero. Full restore and
UART PASS, 2352 external beacons/no drops, evidence SHA
f4de44e86645cc3d61fe355ffecd55652f53b5e42daad8df78991f3a3c9ee7ad.

One bounded identical-candidate repeat passed. Exact selector
0 -> 1 with gate 4; gate 4 -> 5 with route 1, MAC RX disabled
and FE released; RX; verified disable; gate 5 -> 4; selector
1 -> 0; FE inverse. Eleven stable pairs; unchanged force/map
4/66660000, root/probe/power 04000000/0/40000000. 51/51 D68
reads valid, vector changes ONLY ordinary gate 4/5/5, LOCK_UNKNOWN.
15/15 TIMG0 values valid: PRE 262/264/263/263/263, POST_RX
262/263/263/263/263, POST_WINDOW 262/262/263/263/263.
D72_WIFIPWR_GATE_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE.
200000 us requested, 744262 us worker elapsed; unchanged DMA
descriptors and buffers, no native frame evidence. 2261 external
channel-7 beacons, zero drops. Full original flash digest, runtime
and UART-free PASS, FINAL_STATUS=0. Final evidence SHA
ba575919830cd55ebea64d41304caa94c75a8ca0d306597cdf3c707dee9d1f60;
both 27/27 manifest sets verified on Linvora; independent D72
decoder reproduced marker and counts. All 116 legacy model
markers + two D72/profile diagnostic markers, optimized/sanitized
focused fault models, strict checkpatch and RV32 XIP build PASS.
[D72 report](../../experiments/s31-native-radio/wifi-runtime-worker-wifipwr-gate-d72.md).

**Historical D72 next D73 (completed above):** audit only the additional COEX bit on the matched
D72 control (route 1, gate 5 -> 7 -> 5); receiving IDF gate 7,
same selector/map. Require pinned S31-specific evidence, distinct
exact leases and guarded inverse order; no simultaneous multiple
bit change, no deadline relaxation, no speculative RF changes.
D72 is a physical configuration diagnostic PASS, not proof of
destination clock delivery or actual RFPLL lock. Still no native
beacon. All builds/QA on Linvora; W510 bench only. No upstream PR.



## Update: D71 complete on silicon — 2026-12-07 UTC

Kernel feeed99e0807904a3078a43702073a485a756fc6: isolated
default-off WIFIPWR RC_SLOW source selector, bit 0 at 2010f00c,
exact full endpoints 0 -> 1 -> 0. Gate/force/map remain
00000004/00000004/66660000. Seven paired readbacks stable,
MAC RX disabled at both stores and verified inverse before FE
restore. 15/15 valid periodic TIMG0 results with fresh movement
within PRE (263/262/262/263/263); POST_RX 263/263/263/263/263;
POST_WINDOW 264/263/263/263/263. 51/51 D68 reads valid,
LOCK_UNKNOWN. D71_ROUTE_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE.
Requested 200000 us, elapsed 716426 us. Zero DMA descriptor or
buffer changes; no frame evidence. This qualifies route selection,
not WIFIPWR clock delivery.

First identical-candidate attempt stopped in preexisting SAR2/XTAL
inverse before D71; inter-marker 422.426 ms vs 400 ms local budget,
exact predicate unproven. Refusal diagnostic absent due to retained
root device lacking the original DT node. Full restore and UART
PASS, 1557 RF beacons, zero drops; evidence SHA
38aacd6c25969a73cc086354e0aa8b29360661cd555599d07d06d3ab789ac5ec.
One bounded repeat with same candidate and unchanged deadlines
completed D71. 1907 independent channel-7 beacons, no drops.
RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE,
FINAL_STATUS=0. Evidence archive SHA
35a4ea72e0b97a24eab619fbaf5ff92a2213485abe57fe692fff3c0ca0859c6d;
both manifest sets 27/27 and final independent parser reverified
Linvora. 116 regression markers, optimized/sanitized focused
tests, strict checkpatch and RV32 XIP build PASS.
[D71 report](../../experiments/s31-native-radio/wifi-runtime-worker-wifipwr-route-d71.md).

**Next D72:** test only WIFIPWR gate bit 0 using qualified route
control: route 0 -> 1 while gate 4, then gate 4 -> 5 with COEX
off, unchanged force/map and independent guards. RX disable
verified before gate 5 -> 4, then route 1 -> 0. Keep PREPARED
policy exact, independently owned gate lease. No speculative RF
writes; no RFPLL-lock or clock-delivery claim from readback.
No native beacon yet. Correct the failure-only DT diagnostic
separately without new MMIO or relaxed deadlines if needed.
All builds and software QA on Linvora-dev, W510 bench only.
No upstream PR.


## Update: D70-B2 complete on silicon — 2026-12-07 UTC

Kernel 1f29a141523a9f9c5cbaad467741c77c5c4592df: default-off,
read-only TIMG0 periodic calibration diagnostic, exact retained-boot
clock/access/config guards and independent parser. Full native
RC_SLOW liveness established, with count movement in every phase:

| Phase | Counts |
|---|---|
| PRE | 262/264/263/264/263 |
| POST_RX | 263/263/262/262/264 |
| POST_WINDOW | 263/263/263/262/263 |

15/15 valid, approx 151.5–152.7 kHz against 40 MHz XTAL.
D70B2_TIMG0_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED, 51/51 D68
reads valid, route 0/gate 4, LOCK_UNKNOWN. No additional MMIO
writes. The previous failure-only SAR2/XTAL diagnostic run
completed pre-RX and showed live PRE but refused dynamic CALICFG
bit15 (RDY, RO in pinned S31 header; remaining trailing reads
unsampled). Correction masks ONLY RDY in config comparison,
preserves raw word and every other bit/guard; no deadline changes.

200000 us requested, 571349 us worker elapsed; unchanged DMA
descriptors and buffers, no frame evidence. 1607 independent
channel-7 beacons, zero capture drops. Full original flash digest,
runtime and UART-free PASS, FINAL_STATUS=0. Evidence archive
SHA-256 ace458547bb93ba2ded7f0efa3ec581125c80044767d7b6054a538ce28fc5265;
27/27 manifest files and independent decoder reverified Linvora.
116 legacy model markers, optimized/sanitized focused tests,
parser, strict checkpatch and RV32 XIP build PASS.
[D70-B2 report](../../experiments/s31-native-radio/wifi-runtime-worker-timg0-d70b2.md).

**Next D71:** [audited native WIFIPWR source selector](../../experiments/s31-native-radio/wifi-runtime-worker-wifipwr-route-d71-audit.md)
only: default-off isolated bit 0 of WIFI_LP_CLK_CONF, while both
WIFIPWR and COEX enable and force bits clear, PRE liveness and
unchanged policy guarded. Verify exact inverse. Then separate
WIFIPWR gate trial, not both changes at once. No direct delivery
or RFPLL-lock claim. No native beacon yet. No upstream PR. All
compilation and software QA on Linvora-dev; W510 bench only.
The hold in earlier D70-B2 checkpoints is now satisfied.


## Update: D70-B2 native checkpoint — 2026-12-07 UTC

Original-flash U-Boot read-only TIMG0 preflight measured periodic VALID
counts 260/261 (153.26–153.85 kHz against 40 MHz XTAL); runtime,
full digest and UART restored. Native default-off collector prepared
and passed software QA, including 116 legacy model markers, optimized/
sanitized focused tests, strict checkpatch and RV32 XIP build. No new
MMIO writes in the collector. Native physical qualification did not pass.

Three attempts on W510, same candidate digest
d24fded35bb97a3cc61cf0e243951e77b3fe34cf88728e83403da5031c7a8b24:
first stopped at stale host 18-claim guard (actual exact 22); corrected
runner passed. Second and bounded repeat failed in preexisting SAR2/XTAL
restore before RX/TIMG0 capture, POST_CAP-to-SAR2 420.357/416.176 ms
versus 23 earlier successes 328.534–383.133 ms and local 400 ms
deadline. The logged selector 0000ffff is software expectation, not
MMIO readback. Deadline consistent; exact failed predicate unknown.
All three full original 16 MiB digest, runtime and UART-free PASS;
FINAL_STATUS=1 (abort). RF 2266/3130/3100 independent beacons, no
capture drops. Evidence 25/27/27 manifest files reverified Linvora.
See [D70-B2 checkpoint](../../experiments/s31-native-radio/wifi-runtime-worker-timg0-d70b2-checkpoint.md).

**Next:** no repeat of the identical candidate. Instrument only
SAR2/XTAL inverse failure boundary, store attempt/previous guarded
read, local/outer timing slack, no additional MMIO or relaxed
guard/deadline. Native RC_SLOW remains UNKNOWN. [D71 audit](../../experiments/s31-native-radio/wifi-runtime-worker-wifipwr-route-d71-audit.md)
completed read-only: route bit 0 alone with WIFIPWR/COEX gates and
force bits clear, distinct later WIFIPWR gate trial. Hold D71 until
qualified native liveness. No unqualified kernel pushed. Build and
all software QA on Linvora-dev only; W510 physical bench only.


## Update: D70-B2 audit checkpoint — 2026-12-06

Native RC_SLOW liveness remains UNKNOWN. Recovered exact D70-B SPL
app/ELF and matched retained OpenSBI bytes to original FIT. S31 IDF
uses dedicated TIMG0 calibration against XTAL; safe conditional route
and register masks are recorded in the
[D70-B2 audit](../../experiments/s31-native-radio/wifi-runtime-worker-rc-slow-d70b2-audit.md).
The first original-flash U-Boot read-only preflight stopped at the
actual prompt but timed out on a prompt-parser mismatch before MMIO.
Full original flash digest PASS; runtime/UART completion pending
RDC retrieval. Corrected script is prepared on W510. No new kernel,
calibration writes, flash writes, or native RX/liveness PASS.
Resume only after restored-runtime/UART-free evidence is available,
then execute the read-only preflight, evaluate periodic data or
one-shot ownership, and qualify actual native liveness before changing
Wi-Fi routing.

## Update: D70-B completed on silicon — 2026-12-06

Kernel 3d667e206aa1562d9e0eff455cba63bea3708a8d:
default-off root snapshot with paired guarded reads through existing
LP AON and PMU mappings, no extra MMIO writes. The native RC_SLOW
configuration prerequisites are now physically observed:

| Address (all phases) | Raw | Meaning |
|---|---|---|
| 20701000 | 04000000 | RTC slow mux=0 (RC_SLOW) |
| 20701004 | 00000000 | SOSC diagnostic probe output off |
| 207040d0 | 40000000 | PD_OSC_CLK clear in LP active policy |

9/9 root words, 3/3 route words, 51/51 D68 v1 words valid and
stable. D68 v1 exact match, Wi-Fi route 0, LPCON gate 4, both
WIFIPWR and COEX off. LOCK_UNKNOWN and RC_SLOW live=unknown.
D70B_ROOT_DIAGNOSTIC_PHYSICAL_PASS, not RX/liveness PASS:
no descriptor/buffer changes; hold requested 200000 us, elapsed
425929 us. 3,002 independent channel-7 beacons, zero drops.
Original full 16 MiB digest and runtime restored, UART_FREE,
FINAL_STATUS=0. Evidence archive SHA-256:
855e98e3d9682b538c612d2fa079f39cd8b5fb5e162bdaadda027f9b3a31f39e.
All 25 manifest files verified. 116 model markers, extracted model,
parser, strict checkpatch and RV32 XIP build passed.
See [D70-B report](../../experiments/s31-native-radio/wifi-runtime-worker-lp-root-d70b.md).
Private evidence Linvora research d70-b; W510 qualification-20261204/d70-b.
Codex audits d70-b-audit and d70-b-liveness-audit.

**Next D70-B2:** establish fresh oscillator liveness independent
of native modem selector. The reference IDF verified app reaches
startup only after nonzero 1024-cycle RC_SLOW calibration against
XTAL; no captured frequency value or native equivalent. Native
root configuration is compatible but not a liveness measurement.
Audit the exact retained boot/LP owner and RTC-specific APM/PMS
permission at 0x20706024, power/reset path and snapshot latch
ownership before any RTC aperture access. The pinned RTC HAL uses
an UPDATE WT bit27 at 0x20800010 before reading the 48-bit BUF0;
an isolated, qualified pair with independent SYSTIMER timestamps
would establish a positive tick delta. No stale buffer inference,
no speculative strobe, root policy, LP core reset or alarm writes.
An owned external clock-output measurement or audited dedicated
TIMG0 calibration is an alternative if RTC ownership cannot be
established. Only after liveness, isolate Wi-Fi source selection,
then WIFIPWR. No upstream PR. The D70-A and earlier next-step
instructions below are historical.

## Update: D70-A completed on silicon — 2026-12-06

Kernel 587ab1e4af99c671aca0e9fc375b7a5dcf637570:
default-off guarded read-only LPCON Wi-Fi LP route snapshot, separate
from the unchanged 17-word D68 vector; no additional MMIO writes.
D70-A established a repeatable operational differential:

| Field (PRE/POST_RX/POST_WINDOW) | Native | Receiving IDF |
|---|---|---|
| WIFI_LP_CLK_CONF 0x2010f00c | 00000000 | 00000001 |
| Selector / divisor field | none / 0 | OSC_SLOW / 0 |
| Gate 0x2010f018 | 00000004 | 00000007 |
| Power state 0x2010f020 | 66660000 | 66660000 |
| Frame evidence | none | 1 validated beacon |

Both physical runs: 51/51 original words and 3/3 additional route
words valid, LOCK_UNKNOWN. Native v1 matches D68 exactly; no
descriptor/buffer changes. Native D70A_NATIVE_ROUTE_PHYSICAL_PASS,
200000 us requested, 323203 us elapsed; 3,058 independent external
beacons, zero drops. IDF validated one actual received channel-7
beacon in 200 ms; 961 independent beacons, zero drops.
Both runs restored full original 16 MiB digest and runtime; UART_FREE,
FINAL_STATUS=0. All 25 files in each evidence manifest reverified.
Native archive SHA-256:
4a7c17b1c2a4f3a999f6caf66619bc81cce1ee9029cc14719f96e07faf1fa3fd.
IDF archive SHA-256:
9e4711a1a29e26b6aa276d86efefa5adef73c80b26daf955fc0cf9aed5a0e4be.
See [D70-A report](../../experiments/s31-native-radio/wifi-runtime-worker-lp-route-d70a.md).
Private evidence: Linvora research d70-a/{native,idf}; W510
qualification-20261204/d70-a-{native,idf}; Codex audit d70-audit.
Full 116 model PASS markers, optimized/sanitized extraction,
parser QA, strict checkpatch and RV32 XIP build passed independently.

**Historical D70-A next D70-B:** audit RC_SLOW root prerequisites and liveness without
root writes; qualify Wi-Fi LP selector bit 0 alone
(0x2010f00c 0x0 -> 0x1 -> 0x0) with divider preserved, both COEX
and WIFIPWR off (gate 0x4), exact guarded prestate and full inverse.
Only after source qualification, separate WIFIPWR trial (0x4 -> 0x5
-> 0x4), holding the qualified route and restoring it after gate
disable. Selection does not prove clock propagation, frequency or RFPLL
lock. No native frame yet. No upstream PR. D69 and earlier next-step
instructions below are historical.

## Update: D69 completed on silicon — 2026-12-06

Kernel 5977fbce4d08c91f921161f0135dbe39b58f31ee:
guarded default-off COEX clock trial. D69 qualified physically:
COEX bit 1 alone at 0x2010f018, 0x4 -> 0x6 -> 0x4 with the inverse
after verified MAC RX disable; PRE/POST_RX/POST_WINDOW 0x4/0x6/0x6.
51/51 valid readings, PRE identical to D68, only COEX bit changed
in both active vectors, LOCK_UNKNOWN. 200000 us requested, 259282 us
elapsed. 2,992 external channel-7 beacons without capture drops.
**No native frame evidence** (zero descriptor control and buffer
changes); S31_COEX_CLOCK_PHYSICAL_PASS is clock/rollback, not RX success.
RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE and
FINAL_STATUS=0. All 24 private evidence manifest files reverified on
Linvora. Archive SHA-256 b2c6e668f171dc9e93eb4f6cb00b812a6ab1ed50dc235abc65b3ff643c3ba581.
See [D69 report](../../experiments/s31-native-radio/wifi-runtime-worker-mac-rx-coex-clock.md).
Artifacts: Linvora runtime-worker-coex-69, audit d69-audit, W510 d69.
Full 116 model PASS markers, optimized/sanitized D68/D69 extraction,
parser QA, strict checkpatch and RV32 XIP build passed.

**Historical D69 next D70:** WIFIPWR clock bit 0 as a separate discriminant with COEX
off, not a simultaneous 0x7 replay. Exact pinned SDK Wi-Fi LP source
selection and divider are configured before WIFIPWR enable. First
establish whether 0x2010f00c (WIFI_LP_CLK_CONF, selector/divider) is
qualified under native and receiving IDF conditions; reuse measured
evidence where possible, otherwise collect this narrowly scoped
read-only differential before a gate trial. Only with a qualified
source route test 0x4 -> 0x5 -> 0x4. If the route differs, separate
the source route and gate hypotheses. Do not copy entire IDF words,
touch RFPLL/analog or add TX. D69 does not rule out earlier COEX
lifecycle effects or joint dependencies. No upstream PR.

The D68-C/D68 sections below are historical reference, not current
instructions to rerun those completed experiments.

## Update: D68-C completed on silicon — 2026-12-06

The D68-C reference now demonstrably receives on the same S31: one
validated beacon in a 200 ms channel-7 window, 51/51 valid read-only
words, LOCK_UNKNOWN, 1491 independent reference beacons with zero drops,
original 16 MiB flash digest/runtime restored and UART free, FINAL_STATUS=0.
This is **ESP-IDF reference reception, not a Linux native beacon**.

See [D68-C report and D69 design](../../experiments/s31-native-radio/wifi-idf-rx-reference-d68c.md)
and [source/validator](../../experiments/s31-native-radio/d68-c/README.md).
The pinned IDF 08e0d30a SDK and bare-metal compiler now exist at
Linvora-dev ~/d68-c-sdk; source and evidence under the research d68-c
directory. All three evidence manifests have 24 verified files each.
The historical D68 baseline and original D68-C plan below remain context,
not instructions to repeat D68-C.

**Historical D69 design (completed above).** The receiving IDF LPCON
CLK_CONF 0x7 vs Linux 0x4 is now an operational differential. Official
S31 WIFI_CLOCK_DEPS explicitly includes COEXIST, mapped to LPCON bit 1.
Investigate lifecycle placement and toggle bit 1 alone (0x4 -> 0x6 -> 0x4)
under D68 owner/lease/deadline guards with default-off profile, software
models, sanitizer/build QA and physical rollback. Preserve WIFIPWR bit 0
for a separate experiment, do not change digital PMU/MPLL or analog/PLL
state speculatively. The kernel branch is still D68 a590439d. No upstream
PR until native solution is consolidated.

Supersedes obsolete Orion bench instructions in the 2026-12-01 handoff.
Linvora-dev builds, W510 runs physical bench via RDC, Orion retired.
Do not open upstream PR until the native Wi-Fi solution is consolidated.
Keep incremental physically qualified changes in the experimental branches
and preserve raw evidence privately, with hashes and summaries in BSP.

## Current baseline

- Linux: gnfranco/linux, experiment/s31-native-wifi-irq-broker,
  D68 kernel a590439de8f98ef2b1bdb1f4ecec67290112f423
- BSP: gnfranco/esp-linux-bsp, experiment/s31-native-wifi-task-lifecycle,
  D68 physical doc at experiments/s31-native-radio/wifi-runtime-worker-mac-rx-phy-snapshot.md
- D66 FE release and D67 sniffer policy qualified; D68 adds 17-word
  read-only snapshots in three phases. All 51 reads valid/identical.
  D68 no native frame, despite 3006 external channel-7 (2442 MHz) beacons.
- No documented S31 RFPLL lock bit: CP DONE, frequency-cal DONE, controller
  BUSY and digital PLL power are not LO lock. Record LOCK_UNKNOWN.
- Original 16 MiB digest verified after rollback and original runtime
  restored; UART free. W510 physical logs under
  ~/source/esp32s31-bench/qualification-20261204/d68.
- Linvora research root ~/deps/s31-research/wifi-first-20261127,
  D68 artifacts runtime-worker-phy-snapshot-68; audit d68-audit.
  Evidence archive SHA256 08d85bd6ed6b82106fab1c8751488b2e066f9776f80c10c382f736e119cbe8aa,
  24 manifest files verified on Linvora.
- Kernel worktree ~/projects/linux-s31; BSP ~/worktrees/s31-wifi-task-lifecycle;
  build O=wifi-reserve-kbuild-01 under research root, use RV32 XIP compiler
  from ~/toolchains/s31-linux-kernel-gcc-14.1.1 and -j3.
- Do not interpret D68 physical PASS as reception. Guards and rollback pass.

## Historical D68-C plan (completed above)

A standalone, separately flashed ESP-IDF reference must prove actual
passive channel-7 beacon reception and capture the identical v1 vector.
No association, active scan, deliberate TX, probe request, or radio forcing.
Official calibration itself may emit RF. Record exact SDK/PHY version,
chip revision, XTAL, channel, firmware SHA and flash rollback. Restore
original flash with full digest and runtime verification. Keep W510
independent reference monitor, no kernel capture drops.

Cached prior IDF oracle (commit 08e0d30a) is calibration-only, not a
receiver proof. It used LPCON clock 0x7 vs Linux 0x4 (Wi-Fi power
and coexistence clock bits absent on Linux). PMU clock and power words
also differ; RX DAC intentionally off. Compare causally identical
operating phases, not calibration vs RX; do not write speculative
PLL or clock bits. Audit source and native D68 read-only vectors first.
If the IDF receives and vector diverges, isolate the first meaningful
difference; if equal, investigate opaque PHY/BB/AGC or BB→DMA separately.

No complete ESP-IDF installation was found on Linvora-dev or W510.
Partial S31 SDK headers/libs and prior oracle ELF are in
~/deps/archives/esp32s31/orion-20261202/bancada-s31.tar.gz. Use pinned
official sources and budget disk carefully; avoid unnecessary full
checkout on limited Linvora or heavy builds on W510.
