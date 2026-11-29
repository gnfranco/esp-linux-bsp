# Fixed BIAS read diagnostic candidate (software qualification)

Continuation of NATIVE-WIFI-WORKER-PMU-RESERVED-20261129.md.
Linux candidate f2d3c378d271b8a642ac833756abda70eb533d45; BSP parent c1a00091506557835dc2723890ceff68407f9d21.

Default-off esp,phy-bias-read requires the clock-pair profile.
Fixed BIAS regs0/1 read twice each through master1, exact
selector and command echo excluding returned data bits.
No analog slave writes, no PMU low-nibble write, no new RF
permission and no continuation past the vendor ROM boundary.
Original owner/generation, full PREPARED grant, idle samples,
60ms initial admission margin, bounded 10ms command timeout,
repeated data, and final qualified BBPLL latch are checked.
Uncertain completion quarantines; no command-latch replay.
Final selector 0x2d and full sample compared, only qualified
read-result latch updated. Expiry retains existing FE/BB
reversal and independent verification.

Codex CLI executed with timeout 300; exit 124 during its own
build attempt. Final kernel and model were independently
rebuilt outside Codex: checkpatch strict 0/0/0; nine worker
model groups normal and ASan/UBSan PASS (including 15 bias
cases); four lease tests ASan/UBSan PASS. Guard link PASS
122 pinned ROM assignments, RF_EXECUTION_ALLOWED=false.
Legacy clock-pair guard reproduced byte-for-byte per Codex.
Kernel XIP 4261580 bytes, SHA256
28cba0664725ca41b6d33cb9014f8cf84165015367c454d475394bee391d86f8.
DTB 12272 bytes in 12288-byte span, SHA256
60890fa6259e696909cc4f01434631c3bc8cf098c3d849e4611128d572b26bb0.
Guard gzip SHA256
04fed22aa90df480c6dd3f3951e7daf89f779ab7cf68e1aa78d259334caeaf4d.
Private artifact directory linvora-dev runtime-worker-bias-read-01.

Physical test NOT performed. Orion remains on previously
restored stable image. Bias register values unknown. Before
bench, verify hashes, ensure exact rollback spans and UART
ownership, extend the owner harness for both-hart BIAS markers
and actual register/latch observations and the independent
expiry/rollback checks. Do not mark BIAS or RF calibration
physically qualified until the complete bench passes.

## Physical qualification (Orion)

Candidate f2d3c378d271 / ca0b4f2. Verified baseline five
slots and two exact rollback spans, all candidate hashes,
then booted the candidate with both RV32 harts online.
Both hart-pinned worker sessions passed the fixed read
sequence (two reads of each BIAS register per session).
Measured BIAS slave 0x6a reg0=0x77 and reg1=0x77 in both
generations. Final BBPLL latch 0x00c10866 in both. The
worker validated repeated values, command echoes and
selector restoration. Third hold also expired normally.
Dwell 1101/1108/1038 ms; cumulative SAR 3113/6159/6500.
All prior FE/BB/BBPLL, handoff, PM veto, clean detach,
and rebind refusal checks passed. Candidate rc=0;
RF_EXECUTION_ALLOWED=false. No writes to BIAS slave,
no reserved PMU write, no calibration or scan.

Rollback: exact two spans and five slots verified,
restored runtime PASS (both harts, eth0 present), kernel
log screen no matches, UART free, FINAL_STATUS=0.
Evidence archive SHA256 176681a5f8a8312a849c86b0289b1387c63a099df053a07718af008a04746f85.
Preserved and checksum-verified on Orion and linvora-dev
under the existing private experiment directories.

Next gate: independently characterize the two bias
registers and a safe reversible write contract before
admitting vendor values 0xaf and 0x7f. Stable readback
alone is not evidence that these bytes are ordinarily
writable or that all analog side effects are reversible.
Do not treat the PMU reserved-bit issue as resolved.
