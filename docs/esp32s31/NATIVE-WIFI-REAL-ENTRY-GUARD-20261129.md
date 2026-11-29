# Actual register_chipv7_phy entry on Linux RV32 ILP32F

Continuation of NATIVE-WIFI-RF-SHUTDOWN-OBSERVE-20261129.md.
Linux 3539ac3aa85507ca06c678b56c4bcfb1ddb7a7af unchanged.
BSP base f4e33959df9a20fcf5dd8897f873c5c5533ac9dd.
This is a real vendor instruction-stream entry test, CPU-only,
not full RF calibration or permission to write modem registers.

## Build and deliberate isolation

phy-real-entry-guard.c and build-phy-real-entry-guard.py link
the actual pinned private closure-overridden.o, not the previous
recording double, with real strong critical hooks, native Linux
libc/libgcc, and the exact SDK data-only init fixture for
CONFIG_ESP_PHY_MAX_TX_POWER=0. This is a fixture, not an
operational regulatory profile. Six-byte synthetic MAC, 128-byte
init data, 1904-byte calibration storage and full-cal enum 2.
No board MAC exported. No flash/NVS writes from the executable.

Pin original private closure, SDK headers, ROM map manifest and
individual Git blob IDs, exact init object SHA256
89471c942bb1aea042427d03f98d9f77d484adff28934a56291cefe4f073b3f2.
122 unique absolute ROM-map assignments: 121 ROM entry symbols
on two jump-table pages and one SRAM parameter-pointer symbol
0x2f07fc40. These counts do not represent full body pages, call
graph, executable permissions or peripheral dependencies.
All ordinary Linux services resolved by static native libc/libgcc;
no undefined symbols. Exact ELF32 single-float ABI, two ordinary
private user LOAD segments below 1 MiB, no W+X segment. Four strong
callback symbols, actual register_chipv7_phy and phy_close_rf
linked, but latter not called. Entry starts at 0x1102c.
Rebuild with additional pinned object and ELF checks reproduced
stripped executable and gzip byte-for-byte.

Stripped SHA256 d755423034bb458157f43acd7d3faa606016b6bff0f1aa01a80f575fc9554f6e.
Gzip SHA256 9acd8dadaedbafca2faa18f7986e05025f892e520bbaa852a5c480cc80a6d7d5.

Each forked child is affinity-pinned to one hart, cancellation
disabled, CPU-only critical test scope, five-second alarm.
Only anonymous private pages at the two ROM leaf addresses
contain the previously inspected entry/leaf instruction bytes
(see phy-initializer-shadow.c), changed from RW to RX. Private
RW SRAM shadow contains the observed 13-entry seed table and
pointer. These are copied instruction bytes, not real silicon
ROM mappings in this test. No /dev/mem opened, no device fd,
no physical SRAM or peripheral mappings. Fixed anonymous
PROT_NONE page at 0x20109000 deliberately denies access.
No SIGSEGV recovery/resumption; handler accepts only synchronous
SEGV_ACCERR at exact expected address and PC, writes marker and
exits77. Other faults, timeout or return fail. Parent requires
two exit77 results. No claim that full callback graph, cal-data
writes, or future physical isolation is qualified.

## Physical result

Orion s31-real-entry-guard-20261129 reused exact qualified
restricted FE-observe XIP fd899f9d52a26453aa03290a5803e1c18b5dad0d51e2e83fbb181746c98bd86e
and DTB 9f6cd461360fa760ba8258e0b4fe81ce8fbd5a1858aff2e92c770d6db25e9955.
Target payload digest checked; application runs while owner IDLE,
outside clock hold. Both harts entered real register_chipv7_phy,
executed its prologue and initializer using private ROM leaf
copies, reached first physical MMIO instruction at entry+0x6c
(PC 0x11098, instruction c1872783 lw), fault address 0x20109c18,
as expected. Two exact guarded traps, parent rc0.
S31_REAL_ENTRY_FIRST_MMIO_GUARD_PASS 2/2,
S31_REAL_ENTRY_GUARDED_BOTH_HARTS_PASS,
S31_REAL_ENTRY_TARGET_PASS. No RF activation or calibration.
Temporary tmpfs application removed; prior 2 PREPARED sessions,
4 BBPLL reads, FE snapshots, PM veto, clean unbind and LP/PAU
restore checked. Prior ABI and mutex stress payloads not repeated
in this focused run.

## Actual next integration boundary

The first hardware operation is a read-modify-write clearing
bit1 of MODEM_SYSCON_WIFI_BB_CFG at 0x20109c18. Pinned header
SHA256 12dac8bcb6a0db17ce9fcdbd0f11a6a2deb72eba960dca91b588fe8e442c45c5
describes the whole word RW, default zero, without bit1 semantics.
The next local function phy_force_txrx_off_new uses a signed
16-bit nesting count at phy_param+490 and writes the FE TX/RX
field (0x20100890 bits11:8), with calls to ROM delay. Then the
entry calls ROM frequency reset, disable, and I2C-master reset.
Prior FE observations did not qualify these writes or arbitrary
ROM execution. Later RF/BB initialization includes many further
operations. A 1-second clock-only hold is not a vendor execution
lease. Its quiet predicate explicitly requires last_call=0.
The actual calibration needs a distinct kernel-owned active
session with authenticated owner/call lifetime, hardware MMIO
access mediation, ROM executable/body and shared-memory contract,
RF power/regulatory configuration and independent bounded
shutdown or reset/quarantine. Do not remove the guard or expose
generic physical memory access merely to get past the first fault.
Next implementation target is the actual kernel-to-worker resource
interface, not another synthetic successful calibration call.
Direct implementation, no Codex run this round.

Final rollback: exact two spans and five slots verified, corrected
non-radio runtime reset PASS, no screened faults, UART free,
FINAL_STATUS=0, elapsed193.23s.
Verified evidence archive SHA256
50997eaf879877ceff84d1e838d6ab74350fd048dbe6dedc17c7bfca5de916f3,
replicated privately at phy-real-entry-guard-01/evidence-summary.
