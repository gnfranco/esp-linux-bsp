# Native S31 RC measurement checkpoint

Kernel base `8a1d80d413bea1b039642c41fbd6f46d5e5930f1`, BSP base
`a779391d5513502cd21589a55a21ac97205d797c`. Apply
`wifi-runtime-worker-rc-measure.dtso` after the complete TSENS continuous
profile, including `wifi-runtime-worker-tsens-measure.dtso`. The RC
overlay adds only the opt-in property. The original TSENS terminal
profile is available independently.

Both harts must be online and the existing terminal owner must hold the
resources. The same invocation must report `outcome=raw-active` for
continuous TSENS. The preceding physical checkpoint recorded raw
`0x7a` in all eight samples with reset raw `0x80` and READY low. The
corrected wrapper gate was verified against that capture. The raw
criterion carries no temperature accuracy claim.

## Command sequence

Orion source evidence was verified against these ELF SHA-256 digests.

- ECO0 ROM `a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87`.
- Vendor `04a732c4c26947bc38fd5ba48e9d0383f439350add6a3e7c320847cac5bbc496`.

The sequence follows ROM `phy_i2c_rc_cal_set` at `0x2f82a634`, with
arguments (3, 1, 9), then `phy_get_rc_dout` at `0x2f8261ac`.

1. Set slave `0x6b` register 17 bits 5:4 to 3, register 15 bits 7:3 to 1,
   and register 19 bits 5:2 to 9.
2. Set slave `0x61` register 8 bit 2 and slave `0x6b` register 19 bit 0.
   Establish register 19 bit 1 low, then drive it high.
3. Wait at least 100 µs and read all of register 20 from slave `0x6b`.
   The RC code is bits 5:0.
4. Clear slave `0x61` register 8 bit 2 and slave `0x6b` register 19 bit 0.
   Restore the TSENS selector and retain TSENS power and clocking.

Every analog update uses a fresh read and checks changed writes with an
independent read. An intervening read of register 17 distinguishes
otherwise consecutive register 19 reads. When a masked field already
matches, the verified read establishes its value. The low-to-high
trigger still requires a write.

Both slaves use hardware master 1. The selector clears only bit 8 for
`0x61` or bit 3 for `0x6b` during commands. TSENS selector bit 11 is set
during RC commands to isolate the selected slave. CONF2 bits 10 and 5
are clear and native route `0x2004` is retained. The selector stays
within the native 16-bit layout. The sibling latch, selector, route,
live lease, harts and continuous TSENS state are checked during bounded
polls. Idle boundaries check both latches against their evolving
expected words. Each command has a 10 ms limit, the RC phase has
1500 ms, and the RC-only lease is 5500 ms.

## Terminal evidence

Require the continuous raw-active marker, then
`S31_RC_MEASURE_RESET_REQUIRED` with `outcome=read-completed`, then
`S31_MASTER_TERMINAL_RESET_REQUIRED`, all for the same generation.
The RC marker includes the whole register 20 byte, its low six bits,
six local parameters, cleanup masks and readbacks, command count,
elapsed time, route, selector and both command latches. Verify cleanup
bit 2 in `gate` and bit 0 in `cal` are clear, and that route and selector
are `0x2004` and `0xf7ff` respectively.

A fresh command latch and completed register read establish bus
completion. The sequence has no independent RC conversion-ready
criterion. A previously held code can therefore be returned, including
a value that matches a vendor observation. Compare the reported
parameters with the following signed integer arithmetic from
`phy_rc_cal` at `0x2f826242`, called at `0x400116a0`.

- Let `x = (code > 45 ? 50 : code) + 56`.
- Compute `clamp(floor(82*x/200)-8, 2, 40)` and
  `clamp(floor(82*x/400)-8, 2, 20)`.
- Compute `clamp(floor(820*x/(104*d))-8, 0, cap)` for pairs
  (36, 30), (40, 20), (22, 30), and (32, 20), in order.

The worker only reports the derived values. RC filters and RFPLL
programming are outside this phase. The checkpoint performs no TX/RX.
Any refusal after terminal ownership is established leaves the
resources quarantined for external reset. A completed run also
requires external reset. RC hardware qualification is pending.

## Physical result — 2026-12-01

Orion `s31-runtime-worker-rc-20261201` final status 0. Kernel XIP b62c24f979e624e861573e810db6744b6275cb2f85fee89a2c7239b84bb4830e (4290252 bytes), DTB 50d83c21d79cf2d8a554a146aaad97c523e4186c3f15a349bbdfbc325499b1c0 (12839), candidate full c8aabb8d4541bad837e821bff9983396560bb7fefa9a7cac851f6e398da6ff66; archive a244dee5cc77d2b700282d6a62b83a6e4e44575f735bd6ffec5b227c0204f8fe, delta 4071edd8f407aea8555b5b93fc8b9c866715f8199b7ac846ad3ab57bb8825591. Model 17 RC scenarios and all 64 parameter inputs passed twice (optimized and ASan/UBSan, leak detection disabled); previous regressions passed, strict driver checkpatch zero findings. Codex timeout124; subsequent corrections to test fixture: preset count20 not21; mock latch now performs real quarantine phase transition; short lease returns ESTALE before writes rather than terminal fault. Clean build. DT diff only RC opt-in. TSENS raw-active 4/8 nonbaseline samples, raw80/81, READY0. RC terminal: raw=1d code=29 params=26,9,10,8,22,12 gate_mask=04 gate=33 cal_mask=01 cal=26 commands=30 elapsed_us=1326495 route=00002004 selector=0000f7ff ctrl0=002f0669 ctrl1=0026136b. Host independently verified arithmetic, masks, marker order, latch and routing; S31_RC_READ_COMPLETED_PHYSICAL_PASS. Full original flash digest, restored Linux and UART free passed; no kernel error screen matches. Session SHA 3cb7f05d4c5cc0fb2b47eecac004d77a8864c67d5858f9a51f61270aa2210ffb, owner e5a7cd2fea1babf2edb4694d4840e94df4d61314803a8e0ff23c5dfc86364398, UART d8ac030e65634013edd0418fecd2434dd49d1eab35e8ac194562d0ffab5abd87, restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c, restored runtime a2b2dd8f1cb76988560596b1c547821c5f2fd9c640ac39360afe6f21ecec4054. Functional RC read-completed checkpoint, not independent proof of a fresh analog conversion or filter response. RC phase used 1326/1500 ms; allow measured margin for next profile without weakening per-command guards. Next filter programming using dynamically derived parameters, not hardcoded code29. No TX/RX yet.
