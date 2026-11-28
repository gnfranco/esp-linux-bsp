# S31 Wi-Fi physical inactive ICG map lease (2026-11-28)

Continuation of NATIVE-WIFI-ICG-LEASE-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
74582fecc62d055cc5a1cfb69512e47124bd3919.
Full incremental Kbuild xipImage dtbs status 0, no warning/error
lines; checkpatch 0 errors/warnings. Common DT remains disabled.

## Selector finding and scope

Prior PMU CLK_STATE0 0x91080002 decodes bits 22:21 (actual
ICG code) = 0, bit 20 (switch) = 0; main current and target
state fields = 4. Pinned PMU types define sleep=0, modem=1,
active=2 as bitmap indices. New physical read confirms
HP_ACTIVE_ICG_MODEM 0x014 = 0, selected=0, switch=0.
This is a selector discrepancy, not evidence that HP is asleep.
The lease only adds inactive state-map bits 1 and 2, not bit 0.
No PMU, PLL, reset, peripheral clock gate, PHY or IRQ enable
writes. No vendor execution or radio transmission.

New opt-in bench property esp,modem-icg-bench uses existing
named exclusive MMIO resources, narrow regmap configs permitting
only SYSCON 0x0c and LPCON 0x20, and a serialized, synchronous
probe transaction. Initial baseline and silicon IDs must match
previous capture. Recheck HP gate/conf, PMU force policy,
main FSM, selector/switch, and both physical IRQ masks before
every callback; journal only newly added bits. Any unconfirmed
restore faults and latches until reboot (built-in bench driver).
The resource claim and mutex only establish Linux-side exclusion
for this bench; independent firmware writers or concurrent
system power transitions are not proven excluded. No production
ownership or generic clock provider claim. No fault injection
on physical hardware; earlier host model covers simulated faults.

## Artifacts and bench

Private wifi-icg-bench-01. XIP 4310796 bytes SHA256
63cfd5193d0757a844b8e335566ffbebe98361bc25947e36839c4c3fb43b1cda.
DTB 11179 bytes SHA256
5b6a5e7110f8f02da49d377f29a8ed1e1fe53cf1423a6de50488bf2067fbddd1.
Overlay adds only esp,modem-icg-bench relative to prior PMU DTB.
Delta against prior PMU image 95077 bytes SHA256
ad0ae67ebf6530d771d8faa9036f525ed0c9c1c556ef986204abb10fa8a8a348;
verified reconstruction on Orion.
Extended rollback to 4313088 bytes; extra sector 0x91c000
read twice, matching 4096 bytes SHA256
f47a8ec3e9aff2318d896942282ad4fe37d6391c82914f54a5da8a37de1300c6.
Extended backup SHA256
13483c4091c8d59f07eb6e4e770b71878f242b2b4aecb885043d9e6f94a007a4.
Original five slots and exact DTB 12288 / XIP 4313088 spans
verified before write. Candidate write and verification passed.

Actual hardware: Linux RV32 6.18 CramFS, both harts.
MAC 120 virq14 slot20; PWR122 virq15 slot21, both masked.
Initial selector active_cfg=00000000 selected=0 switch=0.
Baseline maps zero, held SYSCON=64606000 LPCON=66660000,
restored both zero. Other checked gate registers unchanged:
SYSCON CLK_CONF=00201002 CLK_CONF1=0 LPCON CLK_CONF=4.
One fresh transaction at probe plus one after unbind/rebind
using corrected 20704000.wifi-irq device name. Both PASS.
Idle IRQ counts zero; no IRQ actions retained during unbind.
eth0 present, both harts online, USB device list observed
(not a transfer or full peripheral regression).
S31_WIFI_ICG_BENCH_PASS, candidate status 0, no screened
kernel faults. One boot, two acquisitions, not two boots.
Rollback full exact spans and five slots verified; explicit
reset confirmed original runtime, both harts, eth0, no screened
faults. UART free, FINAL_STATUS=0.

Private evidence on Orion s31-wifi-icg-bench-20261128 and VPS
wifi-icg-bench-01. Summary archive 21183 bytes SHA256
58dd7e729daee113cfa11cc1cd6bb2edbc3d6f19330d847062bb91dedf91e59c,
manifest verified after transfer. Raw UART on Orion:
candidate 63071 bytes SHA256
59068e7f51689aa503d55ce59ceeb4c32620e79df129d7cb44c5ee7e1d3b01ec;
restored 25757 bytes SHA256
a884f74b17b2185f6f9e8a0038043598426151dc21284ad110ac05fa6b2e51ae.
No raw logs or vendor code published.

## Next gate: actual ICG selection

Pinned pmu_init.c pmu_hp_system_init sets the code per mode
via pmu_ll_hp_set_icg_modem, then invokes immediate modem
code update and ICG switch update. PMU active code bits31:30
offset 0x014, WT update bit31 at 0x104, separate WT switch
update bit28 at 0x0f8 (shared immediate sleep/sysclock command
register). Actual code bits22:21 and switch bit20 at 0x1c8.
Do not replay entire SDK PMU initialization or RMW a WT
command register. Need narrow selection transition, bounded
poll/readback, restoration order, PMU-wide writer exclusion
and shared clock regression. Do not select active code with
unqualified maps/other users. Next PLL source and actual
PHY gate/reset sequence require separate proof. No upstream PR.
