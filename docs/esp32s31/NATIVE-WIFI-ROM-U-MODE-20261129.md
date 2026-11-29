# S31 native ROM execution in Linux U-mode (2026-11-29 UTC)

Continuation of NATIVE-WIFI-ROM-ACCESS-20261129.md. Kernel
experiment/s31-native-wifi-irq-broker remains 24df98b8959a.
No kernel, OpenSBI, DTB or flash changes in this increment.

## Method and scope

The original lab image already exposes /dev/mem to root with
CONFIG_DEVMEM. This is a trusted laboratory experiment, not a
production userspace interface or recommendation to expose
physical memory. No change to memory access policy. Both probes
open /dev/mem O_RDONLY, no writes. RV32IMAC ilp32 static binaries
built with the existing 14.1.1 toolchain, -O2 -Wall -Wextra -Werror.
Only temporary RAM uploads, verified SHA256, removed afterwards.
Each physical experiment records the pre/post boot ID, both harts
online, eth0 present, CramFS read-only profile, and kernel log.
Each workload runs in a child with a five-second alarm; ordinary
U-mode faults terminate the child rather than invoking arbitrary
code in the kernel. A hardware bus hang or fatal machine error
is not guaranteed recoverable by this mechanism.

Read probe: fixed read-only page mappings, sample twice:
ROM chip/ECO 0x2f800010/14, abs jump 0x2f800584, fixed leaf
destination 0x2f821a8c, SRAM pointer slots 0x2f07fc3c/40 and
eight words from the observed table address 0x2f07f944.
Result chip=0x20, eco=0, abs jump=0x5082106f; ROM function-table
pointer 0x2f07f944, parameter pointer zero. First eight table
entries all in pinned mask ROM range. These are raw pointers,
not semantic validation of callbacks or full table contents.
The ten-byte leaf instruction sequence is independently decoded
by objdump as arithmetic sign extraction, XOR, subtraction,
return. No data memory, CSR, peripheral or stack access.
Private abs-body.bin SHA256
a2bac2db2fc223ccc9b998bb8a72c7f9046599e89dcb9810387600803ed5a52b.
No arbitrary ROM routine, PHY initializer or callback is called.

Execution probe: reserve anonymous PROT_NONE VA span of
0x22000, replace only the first and last 4 KiB pages within it
with PROT_READ|PROT_EXEC MAP_SHARED mappings of the fixed ROM
entry and leaf physical pages. Preserve relative displacement
of original JAL x0. No W+X, no broad executable aperture, no
identity mapping required by this pure PC-relative leaf. Compare
exact entry and body fingerprints before invocation. Call through
the mapped original ROM entry, not a copied implementation.
Pin child to each hart in turn, verify actual cpu for each result.
Seven inputs per hart: 0, +/-1, +/-17, +/-INT_MAX; INT_MIN excluded
because its absolute value cannot be represented as signed int.
No RF, clock, IRQ, SRAM or analog state modified by probes.

## Physical result

Read test: S31_ROM_USER_READ_COMPLETE, rc0, stable double
samples. Execution: S31_ROM_ABS_BOTH_HARTS_PASS, rc0;
14/14 returned correct results, each hart 7/7. Both independent
sessions complete with status0, same boot ID within each
session (different boot IDs between sessions), both harts and
eth0 before/after. No screened kernel faults in logs, UART free.
Original Linux remained installed; no flash write or rollback
needed. No traffic regression, long-duration testing, FPU or
vendor PHY execution in this increment.

Private rom-user-probe-01 artifacts:
read-rv32 38064 bytes SHA256
c6a3ca76bdc358ea47d3fb4706dd5e4eafbcdb4587ecfb4afb8cb1e55359e388;
read-rv32.gz 25633 bytes SHA256
7131a0aaa29809fc6df5a145c286d13ce29259a96202ee3475081605a0991f7f;
exec-rv32 42164 bytes SHA256
d2604d113927c21efae9854fdb75c304e90376d1aeff83c305ed2cefa71a3d7e;
exec-rv32.gz 26550 bytes SHA256
5ffa68535e18bb7cedc0d9d3f965c6f93cfb0eb977b71a7046619e4da6bf9775.
Evidence archive 10891 bytes SHA256
2e7f9bc54453688f8a3455be2ac5468638fe0cfb01671c1ba898d005cce3606e,
replicated and manifest-verified in private rom-user-probe-01.
Raw UART retained on Orion:
s31-rom-user-probe-20261129/candidate.uart SHA256
86d56a1500ab77719babb6eff0efadc672cd29360b885ce17abf765d603ae07e;
s31-rom-user-exec-20261129/candidate.uart SHA256
8fcc7247b01e082a0e298fc5b1e2d0d92b3eef34d4a1b48fce9c9972f11c7740.
Probe source published; no vendor binary or raw capture committed.
No upstream PR.

## Next gate

Qualify phy_get_romfuncs/phy_param_addr actual bodies, their
absolute memory references and return/side effects, callback
table ABI and ownership. Pure integer leaf success does not
prove that absolute ROM SRAM addresses, GP-relative accesses,
nested jumps, critical sections, interrupt instructions or
hardware MMIO are safe under a non-identity Linux VA mapping.
Do not install callbacks or mutate ROM SRAM until ownership,
serialization and cleanup are proven. F-only DT remains needed
for vendor ilp32f code.
