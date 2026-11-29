# Scoped 40 MHz crystal tick configuration

Continuation of NATIVE-WIFI-WORKER-FREQ-RESET-20261129.md.
Linux parent 02378b5a37d667e3ae44b01753ee4b27315805b5,
BSP parent dd9ca45dd369af14f8ccb9b7663591573cb37975.
Pinned SDK modem_lpcon_reg.h SHA256
8b70d89d270234d39bc6e0ae439a7e63a86cecceff10c9d4ebeccefb81e62752:
MODEM_LPCON_TICK_CONF_REG at 0x2010f028, RW bits5:0,
default 39. The actual vendor phy_get_xtal_freq obtains
40 MHz and sets the six-bit target to MHz-1. This is
modem timing configuration, not a change to the crystal
oscillator or direct frequency measurement.

Default-off esp,phy-xtal requires the frequency-reset
profile and all previous restricted owner gates.
Fixed READ_XTAL and SET_XTAL require original owner,
PREPARED generation, deadline, successful analog-idle
branch, frequency stage3, verified resource grant and
exact 40 MHz LP clock metadata. Only exact documented
word39 is admitted; double physical reads before and
after one idempotent write. Nondefault word, invalid
request or duplicate rejected; uncertain grant or
readback quarantines. Kernel retains checked state
independently of worker until deadline recheck before
frequency/FE reversal. No changed value to restore.
No arbitrary offset/mask, no new physical aperture,
no active RF grant.

The xtal-mode application executes real vendor instructions,
mediating exact compressed load/store at phy_get_xtal_freq
+0x2a/+0x3a, resuming PC by 2. Existing private memory
canaries and initializer bytes checked. Reject wrong
value38 and duplicate write before continuing. Guard
stops at register_chipv7_phy+0xf6, FE address 0x20100800,
before the first FE bit2 operation and before phy_rf_init.
No full calibration, no RF power profile or scan.
Model test includes wrong order/value, profile disabled,
wrong crystal metadata, tick drift, deadline, post-store
grant loss and expiry recheck. Normal and ASan/UBSan PASS.
Kernel build PASS 26.04s, strict checkpatch 0/0/0.
Direct implementation, no Codex run.
Candidate XIP 4257484 bytes SHA256
2fa7ce132e27baae483e739ff31e4426adb0d4d6bbb78d7a7fd4ce086bf79d79.
DTB 12261 bytes SHA256
bc7e02d41f374b80397af1fdbf4eae523a7546cc00b40388f415dae144617591.
27 bytes remain in existing 12288-byte DTB recovery span.
Do not grow the partition. Consolidate experimental
opt-in properties for future additions.
Delta SHA256
bb1852a99e44317928458065fb4815ea9c3c5c3e856a8929e50cbf596c7fa1da.
Worker stripped SHA256
2f66ce7085fb3b5262ad5f4c1b192690ce69bd2bcd6e464cb9df14b865ef7ee2,
gzip SHA256
be6b426671db6ff42a82f11eec0b9b617b32411cfa9ae29a8562715441479cee.
Private artifacts linvora-dev runtime-worker-xtal-01.

## Physical evidence and remaining harness limitation

Linux 3b2e6724469d81fb53a9f8555f1d78c68582917e.
Orion s31-runtime-worker-xtal-20261129.
Both children reached S31_REAL_ENTRY_XTAL_PRE_RF_PASS.
Exactly two physical reads and two idempotent writes
with mhz=40 tick=39, generations 1 and 2. Application
exit0 confirmed from raw UART command result.
All three generations restored IDLE, elapsed
1069/1056/1026ms, cumulative SAR checks 1033/1999/2340.
Frequency and FE reversal sequence, analog idle checks
and both per-hart negative markers verified offline
from the actual logs. Kernel printk split the first
userspace negative marker inside the word NEGATIVE;
removing the intervening owner printk lines recovers
the exact original marker. Strict live harness
stopped before PM/unbind checks; status1 retained.
Do not claim full candidate regression PASS. These
checks were passed in the previous frequency build,
not repeated to completion here. Chose not to reflash
solely for the parser issue; future harness should
separate console printk from userspace markers.
Exact two spans and all five corrected recovery slots
verified, corrected non-radio runtime reset PASS,
no screened kernel faults, UART free.
Verified private evidence archive SHA256
67f97fdd1dcc5f908f51392e1f47496513768cb464798205a3c46f98b022c702.
Next: FE+0x800 bit2 operation and active RF resource
contract. No phy_rf_init execution or completed RF
calibration yet.
