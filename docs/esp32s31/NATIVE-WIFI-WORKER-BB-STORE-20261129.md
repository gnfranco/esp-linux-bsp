# First physical BB store and mediated FE load

Continuation of NATIVE-WIFI-WORKER-MEDIATION-20261129.md.
Linux parent 73c7850981b66a00ae5fc99c667df2cf35eb456c,
BSP parent 0038a323962dfa11dc7b0d345a47ed31c61777b3.
Default-off esp,modem-runtime-worker-bb-clear requires
the previous read-only worker and all inherited restrictions.

New fixed ioctls CLEAR_BB and READ_FE. Same owner TGID, one
PREPARED generation, original deadline; no generic offset,
mmap, raw MMIO map, RF grant, or ability to extend lease.
First physical store specifically follows the vendor entry's
clear of WIFI_BB_CFG bit1 at 0x20109c18. Because bit1 is
undocumented and all prior reads were zero, admit only a
zero requested word after observed zero, twice-read live
zero and full verified grant. Recheck deadline immediately
before writel(0); double zero readback and grant afterward.
No attempt to set bit1 or modify a nonzero register. Any
unexpected readback or grant loss quarantines. This is
idempotent in observed register value; not proof that every
possible side effect is absent. Kernel-owned BB check remains
until expiry, independent of file lifetime. Compare zero
before clock reversal. No changed value to restore.
READ_FE only after one successful BB store, fixed 0x20100890,
exact held FE word, double read with grant and deadline checks.
One admitted write and one admitted FE load per file.
Wrong order/value, duplicate, stale and foreign TGID refused.
Read-only DT profile does not enable these two ioctls.

The bb-clear userspace build retains PROT_NONE for both MMIO
pages. Exact instruction fingerprint at entry+0x6c, +0x78,
phy_force_txrx_off_new+0x32, +0x4a. On the first load,
ioctl returns actual BB value as before. On first store,
verify computed source operand, reject nonzero and duplicate,
issue one fixed kernel ioctl and resume only upon success.
Next actual vendor function increments its private nesting count,
loads the FE TX/RX control via the fixed mediated read, computes
field 0x800 and reaches next store. At that store, validate the
computed word and exit77 without executing or emulating the
FE write. No real ROM body execution beyond earlier private
leaf copies. No actual RF calibration; no power profile selected.
Both previous guard modes remain available. Existing read-only
worker app rebuilt byte-identical (same gzip and stripped hashes).

Exact ioctl function extracted for host fake-MMIO test
test-wifi-worker-bb-clear.py: normal and ASan/UBSan PASS,
21 negative conditions including grant loss before/after
store, readback divergence, invalid owner, wrong value,
wrong generation, expiry, no backend and FE drift; duplicate
write/read checks. Prior four lease selftests sanitized PASS.
Strict checkpatch 0/0/0, incremental kernel build PASS 27.67s.
XIP 4253388 bytes SHA256
720dc02e14a4c96ba28c7303df32f6483651d2fee1d767c91a7b8a9f998ee884.
DTB 12144 bytes SHA256
3e6ca25cc42c658a26356b743685806335dee66e9adaa1d82ee165a0ca0eaffe.
Delta SHA256
92b60fa8f1cdba61aec6af8c0800a989d38cb2403d24e995590757317b9cd076.
Worker app stripped SHA256
9c39c14074e45c748ca0c077a791f7b6c9fe86b4373817e4fb0226f035faa1bc,
gzip SHA256
730b3062123c643cb5f05953f1faaea551cb1298ebabe4f78bc7bcfa6f657f87.
First load PC 0x115b4; store at +12. Build verifies exact FE
instruction encodings and ELF load policy. Private artifacts at
linvora-dev runtime-worker-write-01; no vendor binary committed.
Direct implementation, no Codex run.

## Physical validation

Linux 091f543412ca2e98e564000295a148c990465789 published.
Orion s31-runtime-worker-write-20261129. Exact target application
digest verified. Both hart-pinned children passed admission and
order checks; actual BB_CFG reads and zero stores verified in
generations1 and2. Exactly two mediated physical BB stores,
both returned zero on double readback. Both real vendor
instruction streams reached FE read and computed next TX/RX
store operand; guard stopped the store. Two mediated FE reads
returned 00800050. Third worker refused stale read after
original expiry. Three PREPARED generations restored IDLE,
expiry service 1037/1036/1030ms, cumulative SAR checks 453/839/1180.
Six BBPLL reads, three stable FE pairs, prior owner audits,
PM veto, clean detach including device node removal, rebind
refusal, same boot ID. No vendor FE write. Candidate rc0.
Corrected recovery restored exact two spans and all five slots,
corrected runtime reset PASS, no screened faults, UART free,
FINAL_STATUS=0, elapsed190.39s.
Evidence replicated and verified at runtime-worker-write-01/evidence-summary,
archive SHA256:
ea213094b0047c3e7a0f734d6e9820d801bbf90e5162669e666e325a320f295d.

Next boundary: vendor force-TX/RX-off sequence with values
0x800 then 0xa00 in FE bits11:8, followed by frequency reset
and disable. A nonzero FE modification needs a separate scoped
hardware transition and recovery contract; the zero BB store
does not qualify FE writes or general vendor activity.
