# LP and PAU handoff apertures on physical S31

Continuation of NATIVE-WIFI-RUNTIME-NEGATIVE-20261129.md.
Linux b3f8d1afc38fba2ed8096767da429088c77c1947.
Manual: Espressif ESP32-S31 TRM preliminary, section 2.10,
Sleep and Wake-Up Process (v0.2 PDF page 91). The wakeup module
starts the LP core; default sleep; sleep flow gates clock and
optionally asserts reset. The PMU wakeup mask is not itself a
drain acknowledgment. Low-power management details incomplete.
https://documentation.espressif.com/esp32-s31_technical_reference_manual_en.pdf

New explicit boot-only esp,modem-handoff-observe, dependent on
restricted runtime negative profile. Exact DT reservations and
read-only qualification of LP_SYS 0x20700000/0x160, PAU
0x20341000/0x400, LP_PWR 0x20804000/0xa8. Existing LP force-on,
verified journal baseline, no PMU LP wakeup, PAU interface clock
enabled/reset released and automatic transitions disabled precede
access. Read exact DATE before double-read of fixed words; reject
unknown ID, drift or all ones. This was an external recoverable
aperture experiment, not guaranteed bus reachability in general.
No writes to new windows, no pointer dereference, no RF call.
Strict checkpatch 0/0/0, XIP/dtbs incremental build and four
lease selftests PASS. Expected dtc overlay fragment unit-address
warning only. New wifi-handoff-source-audit.py: pinned five SDK
files PASS on Orion. LP_CORE_DISABLE bit0 shares SYS_CTRL with
WT system reset bit1, WT flag clear bit29 and R/WTC flag bit30;
do not replay a sampled word blindly. LP_PWR stall indication
is documented active-low, distinct from PMU bit; WAITI text
in LP_PWR header is ambiguous. Use actual power-on bit4 instead.

Candidate XIP 4241100 bytes SHA256
c73016c47c7d1d65858d33cf3fcee1e85e62275273871a7929f2dcd593629ccc
DTB 11865 bytes SHA256
966ff9a4a1f473729038e3e65dfe3a1716b55574fd63d6fc965027a01111f2f4
delta ee295105a6758552f11bd089d84cf8ff1a7801456c4f7c85a97e0383e065c483.
Physical snapshots:
    LP_SYS date=20250923 ctrl=1fffc7f8 clk=00004001
           cfg0=0006414a cfg1=00019064 head=00000000
    PAU date=02309150 conf=00000000 clk=00000000 etm=00000000
        link=00000000 peri=00000000 mem=00000000 ena=00000000 raw=00000000
    LP_PWR date=00250718 cfg=00000700 sts=00000040 ctrl=00000000
           wake=00000000 reject=00000000 wake_cause=00000000 reject_cause=00000000

All three windows and exact revision IDs physically qualified in
the measured boot policy. LP_PWR reports power-on=0, wake mask=0;
PAU link head and observed state zero, automatic PMU transitions
off. This establishes concrete preconditions for a scoped inhibit
experiment, not a drain proof or external reservation by itself.
Nine MMIO claims, two masked IRQs, previous negative admission,
CPU-only ABI on both harts, PM veto, clean unbind/rebind refusal,
same boot ID, no screened faults. Candidate rc0, restore both
exact spans and five original slots verified, original runtime
reset PASS, UART free, final status0; elapsed169.23s.
Orion s31-runtime-handoff-20261129, evidence replicated and
manifest verified at linvora-dev runtime-handoff-01.
Archive SHA256:
69544568453a5c757f41a6813ecf686c861d0c6af9e0d896137a4f7cdef24db0.

Next: restricted reversible LP disable plus PAU clock/reset inhibit,
verified at each step and throughout runtime, with external grant
still zero until scoped reservation and per-write clock checks are
integrated. Never access PAU aperture while clock disabled.
