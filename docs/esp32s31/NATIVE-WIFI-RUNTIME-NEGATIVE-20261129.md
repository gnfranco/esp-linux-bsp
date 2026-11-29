# S31 restricted runtime negative control and physical calibration ABI

Continuation of NATIVE-WIFI-RUNTIME-BATCH-20261129.md.
Linux d47e99e5d848cd8c916a2656cb2d2906786afeab.
Default-off esp,modem-runtime-negative-control requires the independent
root owner, restricted F-only profile, existing PAU/analog and clock
snapshot prerequisites. Move dependency checks ahead of IRQ route
lookups. Set up persistent baseline and runtime model, skip boot
PREPARED dwell entirely. No prepared clock write callback installed;
runtime take/drop and arm are inert EOPNOTSUPP callbacks and external
grant returns zero. This does not forbid ordinary IRQ routing setup.
Admin-only hold_once accepts 1 or 1 newline. hold_status returns
last_start, refusal, phase, generation, journal indices and freshly
checked IDLE baseline. Initial last_start=-ENODATA. Owner mutex,
devres lifetime, PM veto and detach retained. No actual delayed
work, runtime acquisition, vendor activation, or new analog MMIO
read in IDLE.

Codex workspace-write timeout300, exit1 after 206.52s due to usage
limit; delivered patch and extracted host callback harness. Supervisor
fixed signed ssize_t return (avoid unsigned ternary) and explicitly
excluded CONFIG_OF_OVERLAY. Extracted callback harness normal and
ASan/UBSan PASS, including strict input, repeated refusal, baseline
and detach. All four lease selftests normal and ASan/UBSan PASS;
strict checkpatch 0/0/0; incremental XIP/dtbs build PASS. Private
runtime-negative-01/codex-impl.log, glue.c, build.log, final-selftests.log.
No upstream changes; previous profiles retain boot-only write path.

## Candidate

XIP 4237004 bytes SHA256
f3a372a64315eb37b798d9d0c65121cf5f8b05da0f74872ef414cf9ab2c16c39
DTB 11779 bytes SHA256
96a646b6206a249a4a7866dba898d20061bf86431752d87cd5407d41ff18e352
Delta from PAU-tested XIP SHA256
d675add49d3452351fb21eac8e3d4a6b07652af3d892a32ea39a827edface885.
Original five slots and exact two erase spans checked before writing;
candidate flash verified. New overlay adds only the opt-in property.

ABI source now optionally binds itself with sched_setaffinity, verifies
sched_getcpu and reports hart. No dependency on rootfs taskset applet.
Host and sanitizer tests, pinned SDK declaration and archive hash,
RV32IMAFC ILP32F static build and no real RF entry linked.
ELF SHA256 fd2bdb94e82cf0066e2b0d6d9387b577d087338231d6d4d7003e8f8f8e1b1b98
stripped c86e211ceed643f3a933a38adb551816156652edb48709d051653d3c41b59fa0
gzip 96fb66c4b2bf0ae6c3c15c8c19bac6acb0a1e9f12b05ee550a1337692bb16113.
Upload to tmpfs, target SHA256 verified, run separately with CPU0/CPU1
affinity. On both harts: actual phy_get_rf_cal_version returns 102,
1904-byte aligned guarded calibration buffer and 36 negative cases,
4 recording-double raw return codes, ABI preflight PASS. Test double
is not real RF calibration and synthetic MAC not a real factory MAC.
Temporary files removed.

## Physical negative admission and regression

Original boot PREPARED dwell absent. No held analog observation,
no BBPLL transaction. Owner bound; two masked IRQ actions and six
MMIO reservations. /dev/mem and debugfs restricted. LP/PAU/analog
clock observations stable from boot IDLE to three independent runtime
samples. Invalid inputs 0,2,11,x refused without status change.
Three independent valid requests each return EAGAIN:
    refused=1 last_start=-11 phase=0 generation=0
    attempted=0 verified=0 idle_baseline=1
No acquisition prefix or reset pulse. IDLE baseline unchanged after
CPU-only ABI execution. PM freeze veto, same boot ID, both HP harts,
eth0 present, clean detach removes all claims and runtime attributes;
runtime rebind refusal. No screened kernel faults. Candidate rc0.
Both exact erase spans and all five original flash slots restored and
verified. Explicit reset original runtime PASS, UART_FREE, FINAL_STATUS=0.
One candidate cycle, 167.81s. Orion s31-runtime-negative-20261129,
replicated summary in linvora-dev runtime-negative-01/evidence-summary
with verified manifest. Archive SHA256:
c10f6abf8fc7f5c430e9e5ac36757d267390fc46df43dca5d9125d40f27d52e4.

## LP-core contract and next gate

New wifi-lp-stop-audit.py executed against local pinned ESP-IDF
08e0d30a74ad0bfd5a34933142b80f45619ee410: all four Git blobs and
SHA256 pins PASS. SDK ulp_lp_core_stop disables wakeup sources,
requests sleep; reset helper pulses reset, register is WT not a
persistent inhibit. FORCE_STALL (R/W bit18) and STALL_RDY (RO bit1)
exist, but pinned header does not describe drain semantics.
No LP or PAU changes made. Positive external reservation still
missing. Next grouped gate: establish controlled boot handoff and
qualified inhibit/drain or scope-limited quiescence contract for
LP/PAU/SAR, then implement the real owner-backed hold with per-write
checks and delayed expiry. Separately qualify critical callback ABI,
real init data and RF shutdown. No real calibration entry invoked.
