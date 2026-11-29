# S31 restricted PREPARED analog observation

Continuation of NATIVE-WIFI-PREPARED-RESTRICTED-20261129.md.
Kernel 53e2304fde85a4dd75426bb782f2b4cb144e3825.
New explicit opt-in esp,modem-prepared-ana-snapshot with restricted
config (DEVMEM/DEBUG_FS disabled) and independent owner. Reserve the
exact 0x2010f800/0x40 aperture before acquisition; access it only
after full PREPARED policy is verified. No analog command, reset,
selector/route write, LP master access, vendor call or runtime read
of the analog controller. Two double-read snapshots around existing
50ms dwell; verify PMU analog policy 0x40000000 and prepared session
before, between and after observations. Match nine words; reject
invalid date, all-ones, drift, either master BUSY, burst errors,
arbiter disabled. DONE alone not a busy predicate. Conservative
quarantine on uncertain analog sample during the held stage; unlike
Codex's suggested analog-only refusal/checked stop, the supervisor
does not release clocks after possible evidence of competing activity.
No claim of a hardware grant or durable RF quiescence.

Codex CLI read-only review gpt-6.2-astra medium, timeout300, exit0,
elapsed 210.40s. Scope and phase-specific read qualification retained.
Private codex-review.log. Exact kernel predicate tested by extracting
it from source via test-wifi-prepared-analog.py: 24/24 negative cases,
normal and ASan/UBSan PASS, matching baseline and DONE=0 acceptance.
All three existing selftests PASS. Isolated RV32 object compile and
integrated xipImage/dtbs incremental build PASS. Strict checkpatch
0 errors/warnings/checks. Overlay dtc emits expected fragment unit
address diagnostic for reg replacement; flattened DT inspected.

Restricted config unchanged. Kernel XIP 4232908 bytes SHA256
1e2b33b72556d99a6069a5027b09e93b09b8ff7d0312263826b94e45b4d9f7ef.
DTB 11697 bytes SHA256
b2d66b8daf548a86a82f3e8ef7f58a383c3e763a92ea44e5b4da97c093e31e07.
Delta from restricted baseline SHA256
f86d8a80a397bb95322a51563b9c6bbfd9af70e849b271391a1de55cd2c52d87.
Exact reconstruction/flash verification. Original five slots and
two exact spans verified before writing.

Physical observation:
date=02411290 ctrl=00000000/00000000 cfg=0000002d route=00000004
arb=00000042 burst=40000001 timing=07000000/06000000.
All nine words matched the prior qualified held reference;
four samples (two pairs) internally checked across dwell.
63 SAR checks; clocks restored calls=0. Six MMIO claims including
analog aperture and two masked IRQ actions; root /dev/mem open
refused and debugfs absent; three identical LP runtime observations
devmem=0; PM veto, clean unbind and all claims removed, runtime
rebind refused, both HP harts and boot ID preserved. No screened
kernel faults. Candidate rc0. Both original exact erase spans and
five slots restored and verified, explicit original runtime reset
PASS, UART_FREE, FINAL_STATUS=0. No new analog transaction,
runtime analog access or persistent clock hold.

Private Orion s31-prepared-analog-audit-20261129; replicated
linvora-dev prepared-analog-audit-01/evidence-summary with all
manifest entries verified. Archive SHA256:
f204b8c99d6869c0bd26294c9442bfa1493b122b4dcea5292aa9b23dafa5e018.

Next: qualify whether the analog window is safely readable in the
restored IDLE phase under its own clock/power prerequisites; do not
assume from held results. Establish documented LP/firmware and
autonomous analog/SAR ownership and no-vendor release contract
before longer holds. Codex default timeout300 for complex reviews.
