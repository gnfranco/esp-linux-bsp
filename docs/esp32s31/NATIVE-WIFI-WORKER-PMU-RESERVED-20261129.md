# PMU clock-opening reserved-bit gate

Continuation of NATIVE-WIFI-WORKER-CLOCK-PAIR-20261129.md.
Audited Linux 0adcb5394f79d200c6a0dcf994ea37990b21c066 and
BSP c1a00091506557835dc2723890ceff68407f9d21.

## Evidence and decision

The archived ECO0 ROM body `phy_open_fe_bb_clk` at 0x2f823ec0
loads PMU+0x1c at 0x2f823eea, ORs 0x0040000f at
0x2f823ef2, stores at 0x2f823ef4 and returns. Its SHA256
(open_fe_bb_clk.bin, archived slice) is
fd2efdc2467681a8f62f04b18b0adcfaeed31a4ba0555b33f5363752dc0f43f6.

The pinned SDK (08e0d30a) declares bits18:0 of
pmu_hp_clk_power_reg_t reserved and bit22 xpd_bb_i2c.
pmu_struct.h SHA256:
5fc84c7569f9f24e193b0205728a647768c7c289b39d5ce679c50db7d8352e28.
pmu_reg.h SHA256:
b1a04a306b9d7ee908e2f7b083d42b7a634f8687b6ee034cfe6f54f385e0d816.

Previous two physical clock-pair generations observed
PMU+0x1c=0x5dc00000, so bit22 is already set.
The theoretical OR operand is 0x5dc0000f; readback and
side effects of bits3:0 are unknown. Vendor closing
routine has no corresponding inverse (prior analysis).
A software reset/flash recovery proves restoration of
the boot image, not the absence of undocumented effects.

Do not admit this PMU write in the runtime worker or
claim the full clock-opening routine returned. Preserve
TX/RX inhibit, owner/generation, deadline and all exact
grant predicates. Ask silicon vendor for ECO0 field
semantics and a documented recovery contract, or design
a separately reviewed characterization with explicit
reset-domain evidence and independent recovery.

## Independent bias preflight

The previous physical BBPLL reads returned 0xc1 six
times, selector 0x2d and route 4. SDK regi2c_impl.c
chooses master1 for BIAS slave 0x6a under that route.
The planned diagnostic reads regs0/1 twice each via
selector 0xffbd and fixed read command words 0x006a
and 0x016a (WR clear), then reestablishes the known
BBPLL latch via selector 0xff7d and 0x0866. No writes
to analog slave registers, no PMU low-nibble write,
no ROM continuation and no general RF grant.
The bias bytes remain unmeasured; read stability
does not by itself establish safe write semantics.

This note records the decision and existing evidence,
not a new physical test or successful calibration.
