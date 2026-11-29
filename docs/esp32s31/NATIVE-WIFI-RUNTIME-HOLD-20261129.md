# Restricted clock-only PREPARED runtime hold

Continuation of NATIVE-WIFI-HANDOFF-INHIBIT-20261129.md.
Linux c336178450c3f5b4088fa098eb21ef4650112064.
Default-off esp,modem-runtime-prepared-control requires handoff-inhibit
and all existing restricted negative-control prerequisites. Also
rejects CONFIG_OF_OVERLAY. No default DT change. The prior negative
control remains inert without this extra opt-in.

Scope: this exact trusted boot chain and restricted Linux configuration,
no modem firmware or other modem/SAR driver, no vendor call. The actual
LP disabled/power-off and PAU clock-gated/reset conditions are retained
and checked, together with the previously qualified unchanged SAR/XTAL
baseline. CCF/reset providers and USB PHY register accesses reviewed:
they address other fields/windows (private scoped-writers.log).
This is a board-specific clock-only reservation contract, not universal
exclusion of arbitrary firmware, analog transactions, or RF ownership.

Separate raw inhibit predicate from full clock-journal check: the
former must remain valid during intermediate selector/reset subwrites.
Use actual model grant, take, drop, full PREPARED verify and partial
prefix quiet, not a local flag pretending to grant. Guard every journal
write and each PMU selector/WT and BB reset subwrite. Boot paths keep
their existing phase checks. No change to the proprietary library and
no vendor entry path. Read analog aperture only while the full PREPARED
clock state is positively checked; capture stable initial observation
and compare at expiry, without issuing an analog transaction.

Owner-owned delayed work uses monotonic milliseconds, generation
and 1000ms scheduling target, not a hard physical deadline. Start is
serialized under s31_icg_bench_lock. No renewal of a live generation;
subsequent new generation allowed after verified release. Start/expiry
uncertainty latches quarantine. Detach closes admission, retains claims
if not verified IDLE, drains delayed work outside lock before devres
disposal. LP/PAU inhibit is restored only after verified IDLE.
handoff_status still says grant=0: this means no general RF grant.

Source review and direct implementation; Codex usage previously exhausted.
Strict checkpatch 0/0/0, XIP/dtbs incremental build PASS.
All four existing lease selftests normal and ASan/UBSan PASS:
28 grant boundaries and 70 journal faults in model. These are offline
fault injections; no claim that real hardware fault injection occurred.
Private runtime-hold-01/final-selftests.log and scoped-writers.log.

XIP 4245196 bytes SHA256
73d17f0d6e44f1c65c34a84cf2bdcf0029123bc3e14129103cb544d51ad903e4
DTB 11950 bytes SHA256
63de48b6e17a4af0dab3de8632f58cc48c7d7f8e23d4eef0dbfcf07760059820
delta from inhibit-tested XIP
80048a0b0a4fc6aeae304d3c72ba4bbdd1d9b1bbe15ba1f35f09f205620d0848.

## Physical runtime success

Two independent requests made by a short-lived shell, which exits
before the expiry worker runs. Invalid values 0,2,11,x refused before
any state change. Both acquired phase=1 (PREPARED), 18 attempted
and 18 verified steps, no IDLE claim while held. Second start during
each hold refused EBUSY (-16), no extension or second acquisition.
Generation 1 service at 1006ms, 341 cumulative SAR checks.
Generation 2 service at 1018ms, 621 cumulative SAR checks.
Both ended phase=0, attempted=verified=0, idle_baseline=1,
generation retained as 1/2. Analog idle observations remained
identical across each hold; no command to analog controller.
These elapsed values are expiry service timestamps, not the
entire acquisition-to-last-restore interval.
S31_RUNTIME_HOLD_TWO_CYCLES_PASS, S31_RUNTIME_DWELL_PASS 1/2.
No RF calls, no screened faults, nine MMIO claims, two masked IRQs.
CPU-only ABI on both harts, PM veto, same boot ID, clean detach,
LP/PAU inhibit restored exactly, runtime rebind refused.
Candidate rc0.

Next: qualify actual analog transaction arbitration for the restricted
owner, then critical callback ABI and RF shutdown/return contracts,
before invoking the real calibration entry. The clock-only grant
must not be reused as a claim of RF-safe ownership.

Original two exact erase spans and all five flash slots restored
and verified, explicit original runtime reset PASS, UART free,
FINAL_STATUS=0, elapsed176.65s.
Orion s31-runtime-hold-20261129; replicated summary and
verified manifest at linvora-dev runtime-hold-01.
Archive SHA256:
9b8c962791c7f62c2ac841d3f3adf0380be01791bfb1987f29ae291a8ab9fe4e.
