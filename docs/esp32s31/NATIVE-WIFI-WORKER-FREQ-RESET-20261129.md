# Scoped frequency reset/disable and idle analog-master branch

Continuation of NATIVE-WIFI-WORKER-FE-OFF-20261129.md.
Linux parent c436306f92fc67cc19ab95e18c1137611749928c,
BSP parent 7d6b811c1ba6fd5c3df46f5ed1c40adbf387aec2.

## Exact ROM audit

On the corrected recovery image only, use fixed read-only
BusyBox devmem commands in the trusted UART harness. No
flash or RF write, no actual ROM call. ECO0 identity and
exact jump entry 2f80127c (0432306f -> 2f824abe) confirmed.
Two equal reads per word, 32 words each for freq_reset and
helper, same boot ID and screened kernel log before/after.
Orion s31-rom-frequency-reset-20261129, rc0, private raw UART.
Snapshot replicated and SHA256 verified:
6f9d0eeac4a6d2117dffb83fa69ba76cf4c00ef9d0a045123db29ee169bc9061.
GNU RV32 disassembly on both hosts: resetn clears then sets
bit18 of FE+0x1c, 28-byte body fingerprint
52fb1d5614694036ad9eb2df134f7a1be00f272bed4b1bdad40276b479f99dc7.
Previously observed disable sets bit31 then tail-calls
helper 2f8036b8 with a0=2. Helper uses rdcycle and ROM
SRAM frequency multiplier, 28-byte body fingerprint
1318ffb6316e019f46c48adcb59e33f27dce82b43417b5ec2895ccd8ae973691.
Linux substitutes a bounded kernel delay, not ROM SRAM
or cycle-loop execution. wifi-rom-freq-reset-audit.py
pins both bodies and the map, three mutation refusals.
Prior ROM i2c_master_reset invokes indirect callbacks and
writes reset bit26 only when BUSY bit25 set; unbounded wait.
Do not reset a busy master in this experiment.

## Restricted kernel and real entry

Default-off esp,modem-runtime-worker-freq-reset requires
FE-off and all prior resource gates. New fixed ioctls
FREQ_RESET, FREQ_DISABLE, ANA_IDLE. Owner TGID/generation
and deadline, FE stage2 and BB zero, exact double FE
sample and exact analog reference sample, full resource
grant before and after each store. Frequency state must
remain zero in the uninitialized engine. Journal records
before writes; only fixed values admitted. Two reset
stores 0 -> 0 -> 00040000, then disable -> 80040000.
Delay 2us in each step; no arbitrary values or writes.
At deadline, while TX/RX remains forced off, assert
reset with disable retained (80000000), then clear
disable (00000000), then restore FE. Also supports
partial reset prefixes. No reversal before deadline.
Any uncertainty quarantines; the quiet predicate rejects
an outstanding FE or frequency journal stage. This is
control-state recovery, not proof of no reset side effects
or of RF quiescence. ANA_IDLE only accepts the already
qualified idle analog sample, no analog reset writes;
reject busy or drift. No real ROM callback or RF grant.

The freq-reset build retains private RX ROM leaf pages,
PROT_NONE BB/FE/LP pages. The three unimplemented ROM
entries contain illegal zero instructions. Exact SIGILL
PC, si_addr, RA, sequence and successful ioctl required.
First two delay traps resume the vendor instruction stream.
After frequency reset, disable and idle branch, resume
actual register_chipv7_phy_init_param and phy_get_xtal_freq
with 128-byte SDK data-only fixture and private cal storage.
At next guarded XTAL config load 0x2010f028, exact PC and
a0=40, verify private parameter bytes and cal guard bytes,
then exit77. No physical XTAL config access; no complete
PHY init or RF calibration. Prior FE-off build reproduced
byte-identical. No operational TX-power profile selected.
Four previous lease model tests sanitized PASS; expanded
worker model normal and ASan/UBSan PASS: 3 frequency
restoration prefixes and order/analog drift refusals.
Strict checkpatch 0/0/0. Kernel build PASS 25.95s.
Direct implementation, no Codex run.
XIP 4257484 bytes SHA256
773fafffd8bfab06855ae3cb5a23e341b3db0d41f5e392d7e0acb6aa5d46769e.
DTB 12236 bytes SHA256
5d4577815035aa8bd1381d5e5a4afdae2000f1893efb3c3965f5156a25a8ae37.
Delta SHA256
506be8da28abfe053a45c37430f1a90434107d9a5f3488885be5e2c8471b07ab.
Worker stripped SHA256
789b918e12aad9336ed2583a27b491385c0f806c51edbe25de62794d03f48912,
gzip SHA256
176dedb3edfa93e4a3efbd1bc02d661a89bb43b0a4716fb7b68a78df94766bed.
122 ROM assignments, no new physical ROM mapping.
Private artifacts linvora-dev runtime-worker-freq-01.

## Next boundary analysis

Pinned SDK modem_lpcon_reg.h SHA256
8b70d89d270234d39bc6e0ae439a7e63a86cecceff10c9d4ebeccefb81e62752:
0x2010f028 is MODEM_LPCON_TICK_CONF, RW bits5:0,
default 39. The local vendor routine uses the already
qualified crystal service returning 40 MHz and sets
these bits to 40-1. Actual read/write not yet qualified.
After that, the real entry reads RF cal version, sets FE
0x20100800 bit2, calls phy_rf_init then phy_bb_init.
phy_rf_init begins with ROM phy_open_fe_bb_clk and
phy_bbpll_cal, then bias, I2C power, pbus, ADC rate,
TSENS and further analog initialization. phy_bb_init
contains further TX/RX calibration and channel setup.
These are different from the no-vendor-active control
prefix; require a distinct active/shutdown ownership
contract and hardware/regulatory profile. Do not treat
success of this prefix as full PHY calibration.
DTB is 12236 bytes of existing 12288-byte rollback
span; only 52 bytes spare. Future opt-ins must avoid
exceeding that span; no partition change authorized.

## Physical validation

Linux 02378b5a37d667e3ae44b01753ee4b27315805b5 published.
First attempt Orion s31-runtime-worker-freq-20261129:
both hart-pinned children passed the actual vendor entry
and five frequency control stores per generation with
verified readbacks, both analog controllers idle, no
analog reset writes, parameters copied and guarded XTAL
load reached. App exit0 confirmed in raw UART. One
userspace negative-test marker concatenated with a
kernel printk timestamp; strict line parser failed
before PM/detach verification. Bench status1, both
exact rollback spans and all five slots verified,
corrected runtime recovered. Preserve the failed
harness result, not a fully qualified first run.

Retest Orion s31-runtime-worker-freq-retest-20261129:
identical kernel, DTB and app hashes. Only parser changed:
split exact expected marker when followed by kernel
timestamp; retain raw UART. Full test PASS. Two actual
vendor entry runs, both reached XTAL guard with private
parameter checks and cal canaries intact. Exactly ten
frequency writes and eight TX/RX writes total:
per generation 0 -> 0 -> 00040000 -> 80040000 ->
80000000 -> 00000000, then restore FE. Both analog
idle checks PASS, zero analog-master reset writes.
Three PREPARED generations restored IDLE, elapsed
1062/1060/1018ms, cumulative SAR checks 893/1719/2060.
Six BBPLL reads, three FE snapshots, stale-read refusal,
PM veto, clean unbind, LP/PAU restore, rebind refusal,
same boot ID PASS. Expanded model exercised 32 grant
loss boundaries and expiration between the two reset
writes (normal and sanitizers PASS). These faults were
not physically injected.
Exact two spans and all five corrected recovery slots
verified, corrected runtime reset PASS, no screened
kernel faults, UART free, FINAL_STATUS=0.
Archive includes both attempts, ROM snapshot/harness
and SHA256 manifests, verified on linvora-dev:
1b86df1b4310797ba0bb2ea1b651c5f22a25e1bcea5333c046e52dfcad046fb2.
No full RF calibration or scan yet.
