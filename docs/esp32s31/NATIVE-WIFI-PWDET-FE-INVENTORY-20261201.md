# ESP32-S31 ECO0 digital PWDET and FE checkpoint

The base is the physically passed [native master terminal trial](NATIVE-WIFI-MASTER-TERMINAL-20261130.md), Linux `359143f4bc3b70f377d1c464c4d89f431690736e` and BSP `98c8f277e04343d90f7cb50773f174b0910164fb`. Append `wifi-runtime-worker-pwdet-fe-inventory.dtso` to that overlay stack. The default-off `esp,phy-pwdet-fe-inventory` property requires the master terminal profile and inherits its prerequisites and owner. Use the existing worker guard and reset recovery. Require both `S31_PWDET_FE_INVENTORY_RESET_REQUIRED` and `S31_MASTER_TERMINAL_RESET_REQUIRED` from the same generation for a successful inventory.

After the two qualified master stores, the worker takes two complete FE read passes and requires exact agreement. The powered master endpoint checks bracket both passes under the bench mutex. They revalidate the live grant, clocks, RF power, ANA state, restored PBUS, ADC, and TX/RX and hardware-frequency inhibits. The worker checks the existing master phase and lease deadlines before each inventory read. Success retains the terminal ioctl result and reset isolation. Failure after either master store retains reset isolation and withholds the inventory marker. The inventory performs no MMIO stores.

The reads use the existing FE window at `0x20100000`, already mapped through offset `0x8a7` by the inherited PBUS profile. The audit address `0x20701068` falls within the LP AON clock/reset syscon in the Linux DTS. It is absent from the qualified register list and the semantics of reading offset `0x68` are unverified. It is omitted from this checkpoint. The observed low-three-bit target there is `0x4` under mask `0x7`.

## Measurements

- On the first native run, save the 12 full words on the inventory line as the baseline for any later write trial. The native guard already requires FE+0x448 `16100003` and FE+0x894 `00000000`. It also checks frequency `80040000/00000000`, PBUS latch/mode/status `5ffa0000/3ff87fff/00800a50`, and the restored native ANA context with CONF0 `2900e448` and timing `42/42/42`. The other ten words await physical capture. Confirm the baseline on a fresh reset.
- On the pinned vendor ECO0 flow, double-sample the same FE words immediately before and after the original PWDET (stage 6) and FE (stage 7) calls. Capture the existing inhibit, clock, PBUS and ANA context at each boundary, keeping the first powered pair distinct. Retain the original call order and print buffered samples after the flow. Previous vendor observations report unchanged frequency, ADC, PBUS+0x884/+0x88c/+0x890 and ANA through these two calls. Those observations supply context for the new pairs. The vendor PBUS and ANA context differs from the native baseline. See the [analog-master checkpoint](NATIVE-WIFI-ANA-MASTER-20261130.md).
- For FE+0x894, measure its full word across both calls alongside PBUS+0x884/+0x88c/+0x890 and the other restored PBUS words. Look for an isolated bit 20 transition at FE return. Correlate that transition with any PBUS latch, mode, status, target or busy change before deciding how to extend the native guard. The existing native guard requires the entire +0x894 word to be zero. A later FE write profile would need a phase-specific exact expected word while keeping the other PBUS predicates.

## Expected fields and proposed forward sequence

Values below are hexadecimal. Each operation is listed in observed order. For an RMW, the expected result derives from the measured input as `(input & ~mask) | value`. Full stores use mask `ffffffff`. Compare the complete before/after words at each routine boundary, including the bits outside each mask. Resolve any discrepancies against the paired captures before enabling stores.

| Group | FE offset | Mask | Value |
|---|---:|---:|---:|
| PWDET | 810 | ffffffff | 0f0f0fff |
| PWDET | 814 | ffffffff | 00ff0f64 |
| PWDET | 808 | 0000fff0 | 00000500 |
| PWDET | 818 | ffffffff | 0000aaaa |
| PWDET | 808 | 00700000 | 00200000 |
| FE | 894 | 00100000 | 00100000 |
| FE | 408 | 02000000 | 02000000 |
| FE | 408 | 04000000 | 04000000 |
| FE | 444 | 00000100 | 00000000 |
| FE | 408 | ff000000 | a0000000 |
| FE | 40c | 00000004 | 00000004 |
| FE | 438 | 60000000 | 60000000 |
| FE | 40c | 00006000 | 00006000 |
| FE | 444 | 00000800 | 00000000 |
| FE | 448 | 00000002 | 00000002 |
| FE | 448 | 00000001 | 00000001 |
| FE | 86c | 000000ff | 00000004 |
| FE | 448 | 00000001 | 00000001 |
| FE | 448 | 00000002 | 00000002 |
| FE | 438 | 60000000 | 60000000 |
| FE | 40c | 00008000 | 00008000 |
| FE | 420 | 000000ff | 00000057 |

The candidate PWDET boundary has FE+0x808 mask/value `0070fff0/00200500`. The candidate FE boundary has +0x408 `ff000000/a0000000`, +0x40c `0000e004/0000e004`, +0x438 `60000000/60000000`, +0x444 `00000900/00000000` and +0x448 `00000003/00000003`. The high-byte replacement at +0x408 overwrites the two intermediate set bits. At native +0x448 the four candidate RMWs are equal-value stores. Retain their order, and the repeated +0x438 write, in the forward candidate pending the boundary observations.

After the native baseline and vendor pairs agree with the expected effects, add a separate opt-in forward-only profile. At the guarded master endpoint, admit the measured native baseline, then apply PWDET in order and verify its double-sampled endpoint. Keep the candidate `0x20701068` action after the FE+0x808 PWDET operations only if the aperture, access semantics and effect are established. If it remains unresolved, defer that action and treat a FE-only PWDET trial as a partial sequence. Then apply FE in order and verify its double-sampled endpoint with the phase-specific +0x894 check. Keep TX/RX and hardware frequency setting inhibited throughout. Record attempted stores before issuing them, stop on a bad echo, context change or deadline, and require reset for both success and failure. On a future physical forward run, save the native pre-PWDET, post-PWDET, and post-FE words and verify reset returns to the native baseline. Analog temperature, RC, and subsequent calibration are outside this trial.

## Vendor physical capture, 2026-12-01

Orion s31-phy-oracle-fe-prefix-20261201: double samples valid and identical at stage 6/7 boundaries, previous reference markers pass, RF power and inhibit words unchanged. All PWDET fields match expected endpoint. FE endpoint discrepancies caused original prediction parser to refuse (FINAL_STATUS=1); original 16 MiB and Linux restored with no screened kernel errors, UART free. Preserve refusal; do not relabel full qualification. Exact observed boundary words (hex):

| Offset | PWDET entry | PWDET return / FE entry | FE return |
|---|---|---|---|
| 808 | 00184008 | 00284508 | 00284508 |
| 810 | 07072700 | 0f0f0fff | 0f0f0fff |
| 814 | 004f1757 | 00ff0f64 | 00ff0f64 |
| 818 | 000005a8 | 0000aaaa | 0000aaaa |
| 408 | c0000000 | c0000000 | a0000000 |
| 40c | 00000003 | 00000003 | 00000007 |
| 420 | 00000000 | 00000000 | 00000000 |
| 438 | 00000000 | 00000000 | e0000000 |
| 444 | 00000100 | 00000100 | 00000000 |
| 448 | 16100003 | 16100003 | 16100003 |
| 86c | 26240c02 | 26240c02 | 26240c04 |
| 894 | 00000000 | 00000000 | 00100000 |
| LP AON 20701068 | 00000000 | 00000004 | 00000004 |

The LP AON register is documented in pinned SDK register/soc/lp_clkrst_reg.h as RTC_SAR2_PWDET_CCT RW[2:0]. It is not HP PSRAM control; address block verified from reg_base.h. Need qualified resource ownership before native write. FE differences relative to mask prediction: +40c expected 0000e007 observed 00000007; +438 expected 60000000 observed e0000000; +420 expected 00000057 observed zero. No assumption about transient command bits, self-clear or RO status without evidence. For initial forward stage consider PWDET plus only clearly corroborated FE stores, and characterize other fields separately; do not silently omit prerequisites or infer full FE readiness.

SHA256 ELF 04a732c4c26947bc38fd5ba48e9d0383f439350add6a3e7c320847cac5bbc496; app 994dbd52806eb7de17de96b576dda18ee67e985dc5fae862833c6a242d157b48; source 0a0acd2ec233d238952418950174f3ef6c109a930ac33ea60f5d9e037358462f; parser bfdd9210915688420e7aa0585247ac27ce0cc6f83996f72b03e725c64e1e510c; UART 7af757750f93607c4c2c6c36dae0dc0f65778500049168916bae4634e1cc3482; oracle log a42ad21ec8b404d3bfb444eb37dbe76bd35094a85fd59c72fdd8a6c491d5eacf; session afd1cf09ba89471c60697bf5b5c2a3504c85769fedde9ce255bea1fb98e4a4f5. Native 17 cases and previous regression suite passed optimized and ASan/UBSan with LSan disabled (sandbox ptrace limitation); strict checkpatch clean. Codex timeout 124 after implementation.

## Native physical inventory qualification

Linux 167ba730cb90; Orion s31-runtime-worker-fe-inventory-20261201. Both terminal markers passed on generation 1, all 12 FE words exactly equal the vendor PWDET-entry words in the table above. No LP AON observation in this native trial. No new FE writes; does not establish matching analog routing, full PBUS state or FE write semantics. Full original flash verified, Linux SMP/USB/Ethernet restored, no screened errors, UART free, FINAL_STATUS=0.

SHA256 XIP 7ece49e662412051a044b1a0f119befb2914647d89a89b25b673a6a2dc80c9fa; DTB 90019c009f92318dd243a35024502d3bc2240b5906b4adb0dfc3c9dfdfddd272; candidate full 9988af327148fac4731d949c7fff9846416697d911bb2daba70f245c71011e71; session 023e2a3180abd13bee5bf5fc109774d0f8b682739b1080140e813b46c0910f3a; owner b08b3c52adf9d56a40186a0cbd66d9d7b57ac0a91db081393c80df3d62620279; UART f2f743ac86f43f1ca3b97e2befe63e69cd74b1fca7f79f13afffd7841d48b387; restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c; restored runtime 8233bcec7847e53bed755e3940acbda2a82740e2c2d5ead5b4466cb624adc515.
