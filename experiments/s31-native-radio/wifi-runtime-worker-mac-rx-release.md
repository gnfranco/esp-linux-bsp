# D66 RX-only FE release candidate

D65 passed its guarded physical trial with no descriptor writebacks or changes
to the sampled prefixes. D66 is a software candidate pending independent RF
isolation evidence. The programmed TX controls do not establish RF silence,
LO lock, or receive functionality.

The default-off property `esp,phy-mac-on-rx-release-trial` requires the full
D65 profile. The D66 overlay adds only that property. D66 runs the D65 window
with two additional FE stores inside its existing 4 s sub-deadline and keeps
the 200 ms requested hold and 56150 ms combined dwell.

With the exact analog-active PBUS/AGC state, disabled MAC RX, and pristine fixed
descriptors, the driver changes FE+0x890 from `4080ca50` to `4080c850`. This
clears RX force field [9:8] and preserves TX field [11:10]=2, zero TX clock
bits, zero PA masks and the exact DAC-off modem clock word `001be7ff`. The
full RC and joint guards check the PBUS journal, grant, owner, lease and
deadline. The window also checks D64 inventory, both descriptor formats and
the MAC base and control words. The FE expectation changes only after paired
readback, and the complete guard is rerun against the new journal state.

The FE inverse runs immediately after guarded MAC disable and before the
fixed-offset snapshots and AGC/PBUS/clock inverse. An uncertain edge stops the
sequence. The terminal MAC-clock path pins DMA and MMIO claims through
mandatory reset. D66 adds no TX or policy writes.

Successful software record order:

1. D64 inventory completion and the D65 pre-window raw/active records.
2. `S31_MAC_RX_RELEASE_STORE edge=release from=4080ca50 to=4080c850`, then
   `S31_MAC_RX_RELEASE_VERIFIED edge=release fe=4080c850`.
3. D65 CTRL write-ahead attempts 1 and 2, for `8005b000` and `0005b000`.
4. `S31_MAC_RX_RELEASE_STORE edge=restore from=4080c850 to=4080ca50`, then
   `S31_MAC_RX_RELEASE_VERIFIED edge=restore fe=4080ca50`.
5. Fixed snapshots and the completed `S31_MAC_RX_WINDOW` summary with
   `disabled_verified=1 analog_restored=1 pinned=1`, then
   `S31_MAC_CLOCK_RESET_REQUIRED`.

STORE records are write-ahead. A missing VERIFIED record means the edge
did not qualify, and the window failure stage identifies the stopping point.
The independent parser accepts D66 records through
`validate_d65.validate(log, base, release=True)`. The result describes only
the guarded window and bounded descriptor/prefix evidence.

## Physical qualification — 2026-12-06

Kernel 5e570097ce7e2982a2630a4e6faf7c567fe2f175. All 57 model groups passed optimized and ASan/UBSan (114 markers); 21 D66 cases. Full RV32 XIP build clean, strict checkpatch zero findings. Maximum driver frame 1280 bytes. DT difference only D66 property.

FE release 4080ca50 -> 4080c850 verified at 106.361021; inverse verified at 106.718019. D65 window elapsed 252207 us, four descriptor controls unchanged 822a08a8, sampled prefixes all zero, next/last/event zero both sides. Physical PASS is for guarded control transitions, NOT reception. RFPLL channel 7 word 18b3333, cap5/7=07/07 cap12=02, CAL DONE high without fresh edge. LO lock not independently established.

W510 concurrent software monitor on managed channel 7 recorded 2947 reference AP beacons, zero kernel drops. Monitor removed, managed connection preserved. This establishes reference signal availability, not absence of S31 RF emissions.

Original and candidate complete 16 MiB digests verified; original boot, UART free, FINAL_STATUS=0. No external USB storage validation. Evidence archive SHA256 e0cd1a6bfe355ff669b73821d38d03ef0c40d40e2673473f4643e14f00743a42; all 18 manifest files verified on Linvora. Candidate full SHA256 a87ca1f454bc539d35098d83cf70b8702d01b5f43e735b1a5dc38c4a50c8024d. Original SHA256 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.

Next isolate sniffer policy, preserving TX masks and independent RF limitations. No received frame or beacon proven.
