# S31 staged boot-prepared clock lease and PHY parameter-copy test (2026-11-29 UTC)

Continuation of NATIVE-WIFI-PERSISTENT-CAL-LEASE-20261129.md
and NATIVE-WIFI-PHY-INITIALIZER-20261129.md.
Kernel f1c99c9ad3ac8ed2a394295ff5be78aad5f88aae
on experiment/s31-native-wifi-irq-broker.

## Physical backend scope

New opt-in esp,modem-persistent-prepared-bench, boot only.
Requires previous clock/SAR/XTAL opt-ins, IIO disabled, existing
probe mutex and masked Wi-Fi IRQs. Reject simultaneous analog
read bench; no analog master reset or transaction in this path.
Default/nested physical bench retained. The local radio admission
is not an exclusion guarantee against firmware or all other
hardware owners. No user mapping or runtime acquisition API.
No vendor activation, no call ticket, no calibration or RF.
The state machine now drives a real synchronous backend:
7 logical resources, 18 acquisition journal steps, 17 reverse
writes (BB reset is a single pulse, never replayed on release).
Use qualified BB reset helper, including cautious deassertion.
Journal attempted step before operation, verify expected words
and SAR/XTAL at each boundary, refuse further writes on doubt.
The selector check uses the documented code/switch fields,
not an assumption about unrelated PMU dynamic state bits.
PMU power state and HP control/source word also checked.
Hold PREPARED for 50 ms, verify again, release in reverse.
Require IDLE, empty journal, restored baseline and local grant
released. The bench-only quiet predicate relies on the fact that
no vendor execution or asynchronous radio operation is admitted;
it is NOT a general proof of RF quiescence. Quarantine latches
until reboot; current stack-scoped probe context/devres lifetime
does not yet implement a persistent runtime backend on failure.
Do not enable vendor calls on this path.

Codex CLI 0.172.0 gpt-6.2-astra medium, timeout300, exit124
during review. Supervisor completed review, kept final local
grant order, rejected conflicting opt-in, used qualified selector
fields, verified final IDLE and added journal selftest.
Private codex-phy-backend-01/agent.log. All three selftests
(clock-lease, cal-lease, prepared) passed normally and ASan/UBSan.
Exact stage table tested for 35 individual write failures and
35 readback-drift injections across acquire/drop; no subsequent
write after uncertainty. Strict checkpatch 0 errors/warnings/checks
with generic FILE_PATH_CHANGES advisory ignored.
Header SHA256
300fc517711f39ee7d88f6830df3fafdabe3295f0173d65ae99daf59e2199790;
test SHA256
261e72c9acd68ab56344164f5715dcb06be0f9db2410762c89709b7db9474558.
Full incremental xipImage/dtbs build status0, no warning/error lines.
Private wifi-prepared-bench-01:
XIP 4323084 SHA256 4157517a41be02da95b5a08025648d42a8a4119d0dd35fbe33fcc3c41b546dc6;
DTB 11590 SHA256 862d3530e444b48bcec825f9e9c2c002dbf185ba925be82c7d27c78f9d9f526c;
delta 142065 SHA256 c8e5f04c265d9cb222d2746cf072a0ac686f61fc97e0c40e62d000bacdf095eb.
Derived from known board DTB + prepared overlay + F-only overlay.
Removed analog aperture and opt-in; no other changes to F-only DT.
Original backup extended to 4325376 bytes, SHA256
b1fdcb74ea61f91bd803d32a1caf1a59187374b9b948d1b8fc924ce4be59140e;
additional sector 0x91f000 read twice identical.

## CPU-only parameter-copy leaf

Actual pinned libphy.a routine register_chipv7_phy_init_param,
linked directly against archive with --gc-sections --no-relax,
toolchain 14.1.1, RV32IMAFC ilp32f static, no unresolved symbols.
The retained leaf has no calls or hardware access. No ROM or
physical state mappings. Three distinct synthetic 128-byte
input patterns; exact comparison of all 492 bytes against
independently derived seven copy ranges totaling 71 bytes.
Check source unmodified; restore initial local parameter object.
Synthetic data must never be used for physical RF calibration.
Real country/regulatory init data, MAC and 1904-byte calibration
storage remain separate prerequisites. No vendor binary or data
published. Private phy-param-leaf-01/test.c SHA256
ee981c5edc9f04ba53bf6af9c6e7503f0262374be03bafaa950f5ac0a7d009bc;
leaf-rv32 38444 bytes SHA256
e0bfebbd23d78473690ced59cd7bf64c1597ee4500aa47dac1ab4714386bda43;
gzip 23590 SHA256
777b4b1efe35cb8672c4cadc4103b426551eb56e42176097823106845f7299c3.
Build: riscv64-esp-linux-musl-gcc -march=rv32imafc -mabi=ilp32f
-std=c11 -O2 -Wall -Wextra -Werror -fno-pie -mno-relax -static
-no-pie -Wl,--gc-sections,--no-relax,-Map,leaf.map test.c libphy.a
-o leaf-rv32; strip --strip-all; gzip -n -9.

## Physical result and rollback

One candidate boot; original five flash slots and both exact
spans verified before writing. Candidate SHA256 verified.
BB reset asserted 0x100 and restored 0. Held CLK0=0x10201002,
CLK1=0x003be5ff, 50ms dwell; release complete with calls=0 and
57 SAR/XTAL checks. Wi-Fi IRQ driver bound, both IRQ counters
zero at observed /proc/interrupts snapshot. F-only Linux on both
harts. Parameter leaf temporary RAM upload verified SHA256,
three pattern comparisons passed and source unchanged;
S31_PHY_PARAMETER_LEAF_PASS. Same candidate boot ID, both harts
and eth0 before/after, no screened kernel faults. No actual
radio execution, analog transaction or traffic regression.
S31_PHY_PREPARED_AND_PARAM_PASS, candidate rc0.
Exact two erase spans and all five original flash slots restored
and verified, explicit reset original runtime confirmed,
UART_FREE, FINAL_STATUS=0. Evidence archive 20640 bytes SHA256
94b7f0a44eb41a8091f8a5feb52060e169a1d912fee412ec9bb3990a6189d005,
replicated and manifest-verified in private wifi-prepared-bench-01.
Raw UART on Orion s31-phy-param-leaf-20261129:
candidate 93723 bytes SHA256
9d0a8f59c6ed3b39a52f02774dfea19bc049e1dcab9e120c35bee5eea84ae558;
restored 25760 bytes SHA256
32d21cd6ec15466fab50666e2323eae25372b16d8f140de5c33fd9978738481b.
Temporary Codex-generated duplicate build trees removed after
preserving their logs; no unrelated worktree changes. No upstream PR.

## Next gate

Promote the staged PREPARED backend to an actual runtime-owned
session with independently pinned kernel context/resources and
controlled lifecycle. Prove suspend/unbind/owner-exit behavior,
local exclusion and a no-vendor release path before allowing
physical PHY calls. Implement actual analog critical-section
callbacks and controller ownership, real RF init data/MAC and
safe RF shutdown. Current boot-scoped acquisition is not a
runtime lease; clocks are restored before userspace executes.
