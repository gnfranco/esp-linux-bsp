# Kernel-owned read-only PHY worker and real instruction mediation

Continuation of NATIVE-WIFI-REAL-ENTRY-GUARD-20261129.md.
Default-off esp,modem-runtime-worker-read requires FE-observe and
all prior restricted profile gates. No default DT change.
Experimental /dev/s31-phy-worker, miscdevice mode0600, CAP_SYS_RAWIO
on open and ioctl, single owner with retained struct pid TGID.
A file carries only owner identity and generation, no backend pointer.
Kernel owner mutex serializes start, read, expiry and detach.
Other open and sysfs start while owner exists refused EBUSY.
Inherited descriptor use by different TGID refused EPERM.
One START per file; duplicate refused EALREADY. No renewal.
READ_BB fixed at WIFI_BB_CFG 0x20109c18, only PREPARED and matching
generation before deadline. Full verified grant before and after
double-read; reject all ones/drift and quarantine on uncertainty.
Expired or not-started read ESTALE; unknown ioctl ENOTTY.
No mmap, write, arbitrary offset, vendor ticket or RF grant.
Release of file does not cancel independent deadline. No vendor
operations can be in flight in this restricted read-only profile.
Detach disables backend access before disposal, misc deregistration
outside bench lock, existing delayed work drain and quarantine policy.
Existing clock restoration is valid only for this no-vendor profile.
Snapshot copy_to_user occurs after unlock: the result was valid at
acquisition, not a promise of future ownership.

UAPI include/uapi/linux/esp32s31-phy-worker.h. BSP build script accepts
optional kernel tree and uses exact UAPI copy. Actual vendor entry,
private anonymous ROM and SRAM copies as prior test. MMIO page stays
PROT_NONE. Exact SEGV_ACCERR at first load PC (entry+0x6c), fixed
address 0x20109c18: Linux ioctl syscall in handler obtains real word.
Emulate only lw a5 in saved context, advance PC by four.
Real vendor instruction stream resumes and performs bit-clear.
Second synchronous fault at exact store PC entry+0x78 requires
a5 == observed word & ~2; terminate child with expected exit77.
No store emulation, no physical vendor write. Two separately pinned
children, one per hart. Third worker checks stale access after expiry.
Negative cases before start, sysfs contention, second open, unknown
ioctl, foreign TGID, duplicate start. No claim of complete callback
graph, calibration or general RF shutdown.

Incremental XIP/dtbs build PASS, strict checkpatch 0/0/0.
Four previous model selftests ASan/UBSan PASS: 28 grant boundaries,
70 journal faults; these are not physical fault injections.
Candidate XIP 4253388 bytes SHA256
96ee8b1d787b3466ecb026e8202227aa772200698751005ed8f5862668f39556.
DTB 12098 bytes SHA256
c615e61cdcc7cbe4b4db9a1dfa74dca6a996bef098c5233e14ae10bd37b27073.
Delta SHA256
540033b759d87333447b01aeb41d8fb0eb86983b416e1bf31bc395d2ab85258c.
Private worker-app-final guard-rv32 stripped SHA256
39e10b99b2ac2ccc6ec1a522b9dd51c84909e7672e793494eaad415ac61935f8.
Gzip SHA256
0ab60e479bc839cd680c20a2adcde5a6d396383016a263cf4476568051afcc08.
122 ROM assignments, exact first guarded PC 0x113d0,
store PC 0x113dc. No physical ROM execution or RF calibration.

## Physical validation

Linux 73c7850981b66a00ae5fc99c667df2cf35eb456c published.
Orion s31-runtime-worker-20261129. Exact target application
digest verified. Both hart-pinned children passed all six
negative admission cases, actual physical BB_CFG read returned
00000000 for generations1 and2, resumed exact vendor instruction
stream and stopped at guarded store. Third worker refused stale
read and duplicate start after original expiry.
Three PREPARED generations restored to IDLE, expiry service
1020/1017/1038ms, cumulative SAR checks 418/769/1110.
Six BBPLL reads and three stable FE pairs; full prior restricted
owner audits, PM veto, clean unbind (including misc node removal)
and rebind refusal, same boot ID. No vendor physical write.
Candidate rc0, exact two spans and all five corrected recovery
slots verified, corrected non-radio runtime reset PASS, no
screened faults, UART free, FINAL_STATUS=0, elapsed199.85s.
Evidence replicated and verified at runtime-worker-01/evidence-summary,
archive SHA256:
12cd619171df7025fa93c6a6c64c71571ed7728a13e92b71d57ca3a8bb2bcf27.
Staged checkpatch has only FILE_PATH_CHANGES advisory due to
new experimental UAPI header; no official maintainer assignment
made. Ignoring that advisory yields zero errors/warnings/checks.
Direct implementation, no Codex run in this validation.

Next: dedicated scoped write mediation with verified preconditions
and reversal, explicit vendor-active lifecycle and separate bounded
quiet/reset contract. Do not equate the read-only worker with a
calibration or RF grant. No generic MMIO exposure.
