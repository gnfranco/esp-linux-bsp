# Powered BBPLL reg4 admission audit

Linux `20502d03c35ee758b8f1d9b7a7969c8411e2707d` and BSP
`afa80dae27b8b24ea628cc25ec114ec782716a4b`. The current evidence
blocks a powered REGI2C transaction and its opt-in overlay. The
first candidate remains a powered reg4 observation after exact PBUS
group and software timing restoration, before RF off.

## Route and status evidence

| Context | Route and selector | Observed boundary |
| --- | --- | --- |
| Linux powered SDM | CONF2 `0x4`, CONF1 `0xffed`, master1 command `0x0063` | Ready latch `0x005b0063` twice. Controller +0x0c bit 24 was observed set during the powered path and clearing asynchronously after RF off. |
| Linux BIAS latch restore | CONF2 `0x4`, CONF1 `0xffbd`, master1 command `0x016a` | The restore command runs after RF off and +0x0c settles to `0x06000000`. It must reproduce the pre-power BIAS latch. |
| Linux RF-off BBPLL | CONF2 `0x204`, CONF1 `0xff7d`, master0 commands `0x0466` and `0x0866` | Two reg4 reads returned `0x63` on both harts, with bits 3:2 clear. Fresh reg8 reads replace the reg4 latch and verify lock and calibration health. |
| Official powered PHY | CONF2 `0x3fa04`, CONF1 `0x00ffff7f` at the BBPLL/ADC stage returns | Confirms the vendor BBPLL selection in its own setup. The snapshots sample the master1 latch and omit +0x0c and the master0 reg4 result. |

The SDK source cached in `phy-regi2c-sources-11`, with blob IDs and
SHA-256 in `sources.tsv`, defines +0x0c bits 31:24 as RO I2C1 status
and routes BBPLL using CONF2 bit 9. The SDK read encodes slave and
register with WR clear. This supports `0x204` / `0xff7d` /
`0x0466` as the Linux master0 candidate encoding. It supplies no
semantics or settling bound for I2C1 status bit 24 when selecting
BBPLL under the Linux powered grant.

In the actual driver, `s31_worker_rf_pwr_probe()` captures the stable
powered +0x0c word, selects SDM, then preserves that word through PBUS
and SW timing. `s31_worker_bias_sample()` retains bit 24 for the SDM
selector and masks it for selectors such as BBPLL and BIAS. A BBPLL
selector change with powered +0x0c expected as `0x07000000` would fail
that comparison. Normalizing the expectation would lose the evidence
needed to qualify the powered transition. `s31_worker_rf_final_bbpll()`
uses its selector/route sequence only with RF off.

Sources are [vendor sequence and RF power diagnostics](NATIVE-WIFI-VENDOR-SEQUENCE-20261129.md),
[RF-off reg4 qualification](NATIVE-WIFI-BBPLL-REG4-20261130.md),
[SW timing qualification](NATIVE-WIFI-REGI2C-TIMING-20261130.md),
and the [vendor stage snapshots](../../experiments/s31-native-radio/vendor-phy-oracle-rfpll/reference-stages.txt).

## Evidence required for admission

- Establish full +0x08, +0x0c, and +0x18 status words and their settling
  bounds at each powered selector/route step and its inverse. Cover
  the transition from SDM with route `0x4`, the BBPLL-only route bit,
  BBPLL selection and master0 command completion, then the return to
  the powered SDM selector and route. Establish that this sequence
  preserves the qualified PBUS, SW timing, FE/BB and prepared grant
  context. The same full-word checks apply after the inverse.
- Establish powered fresh master0 reg8 completion and healthy readback
  with the expected command echo. Preserve master1 if untouched. If an
  intermediate BIAS read changes master1, qualify its powered selector,
  status and fresh BIAS byte, then verify the SDM latch through a fresh
  SDM read before shutdown. The existing RF-off BIAS restore and final
  dual-master reg8 checks must still run. A saved CTRL word is a result
  latch and must never be replayed as a command. Fresh reg8 results may
  change the low nibble within the existing health predicate.
- Bound the forward phase and inverse separately. Before any store,
  reserve time for the inverse, RF off and settling, BIAS inverse,
  and final health checks. Use fixed command and phase deadlines
  within the fixed 2300 ms session if measured margins fit. Any
  dedicated fixed session would require timing evidence. Grant loss
  or uncertain completion after issue must retain pending state and
  quarantine. Test expiry, drift, busy, bad echo, inconsistent data,
  unhealthy reg8, and restore failures at the actual driver
  boundaries, including exact context restoration on success.

The ADC profile is a separate gate. It needs repeated powered reg4
with bits 3:2 clear, verified ownership over FE+0x448 and shared
ADC/SAR clocks and consumers through both directions, and a stable
`0x16100000` baseline. Its proposed digital sequence is
`0x16100000 → 0x16100002 → 0x16100003 → 0x16100002 → 0x16100000`.
The vendor trace proves its own digital endpoint. Linux ownership
and the powered reg4 byte remain open.

## Minimal native passive beacon path

1. Close the powered observation first. For sustained reception, trace
   a fixed-channel RX-only FE and RFPLL setup and inverse, with channel
   settle and independently qualified lock. The official PHY sequence
   reaches RFPLL charge-pump calibration, but its final command latch
   does not establish lock or transfer that recipe to Linux.
2. Establish independent TX exclusion before RX enable. Audit the
   FE TX/RX controls and MAC paths for automatic ACK/response,
   active scanning and TX queue start. Keep TX DMA disabled and
   qualify RF silence during bring-up, receive, expiry and faults.
   The current driver's FE observations explicitly leave RF quiet
   unestablished. Vendor calibration may emit RF.
3. Establish RX descriptor ownership and DMA addressability, cache
   synchronization, buffer bounds and teardown. Start with one fixed
   channel and a bounded beacon capture. The pinned IRQ audit traces
   MAC/PWR sources 120/122 to `wDev_ProcessFiq` and
   `lmacProcessRxSucData`; the same ISR reaches TX completion. Its
   status/ACK and RX descriptor contracts need separate evidence
   before enabling a Linux-owned RX interrupt path. Verify stop,
   drain and power reversal in the presence of pending RX.
4. Confirm reception with CRC-valid beacons from a known BSSID on
   that channel and independent TX observation. The community
   SoftMAC profile's passive scans provide a functional reference
   for reception with the separate radio payload.

Sources are the [native IRQ contract](NATIVE-WIFI-IRQ-CONTRACT-20261128.md),
[vendor RF/PHY sequence](NATIVE-WIFI-VENDOR-SEQUENCE-20261129.md),
and [community profile results](WIFI-PROFILE.md).

## Host verification

Ran the extracted worker, dual-master comparator, legacy BBPLL, FE,
prepared analog and PAU suites at the pinned Linux revision. All six
passed both optimized and ASan/UBSan builds. Leak detection was disabled
for the ptrace sandbox. The worker suite covers 24 RF-off reg4 cases and
the existing powered SDM, RF inverse, PBUS and SW timing regressions.

The legacy BBPLL mock indexed a nine-entry offset array using the
expanded analog sample count. It now mirrors the legacy profile's
zero-filled trailing fields and verifies their rejection at the
final full-sample comparison. Strict checkpatch passed the test diff.
The pinned Linux commit has one checkpatch warning for its commit
description line length.

## Follow-up physical vendor reference

Orion s31-phy-oracle-powered-bbpll-20261130/bench, FINAL_STATUS=0, full original flash and Linux restored, UART free. Passive double snapshots at 4 stage entries/exits (16 records); all pairs identical. Vendor +0x08/+0x0c=07000000/07000000 and burst=40000001 throughout. Master1 005b0063 throughout. CONF2=0003fa04 throughout. Stage2 (BBPLL) changes CONF1 00ffffef -> 00ffff7f, master0 00000000 -> 00630466. Stage3 (ADC) master0 -> 01630466 (vendor wrote same byte), FE448 16100000 -> 16100003. Stage4 (master init) +18 2900e408 -> 2900e448. Timing words 42 -> 84 at stage1. This demonstrates powered vendor reg4 byte 63 AFTER vendor mask write and unchanged controller status across the sampled endpoints; does not establish exact Linux selector transition, pre-mask byte, or all transient settling times. Linux powered candidate may now test exact 07000000 expectation with narrow route and selector, not vendor broad values. No need to modify analog byte if fresh Linux powered reads already satisfy mask.

ELF SHA256 91f447b9c87de6fab8709c4190b34d2a576efae5c213ee681acb077e686560a5; app 325e3d30c74d4e2af3e0573896f0eea12f3b8637ec23f0d418d1d95c52bed406; source dc7c184f6fd1c1910310f2885dbd3407101a2a5dc80c5c812fd433ba06fee683; parser fc7ef3c7fd6846cac5b367083b96fcbd3712d5b7f803db0a0b6bc6a8f9530100; session f84e57fb818ee06e1d61f91bc66a1394b8777820389a2c15830b5b73471bb782; UART 19d35689a92c21a46622a0994a0f1bff59993993f33220a8b09395e50e8b409d; oracle.log f253dd1769db2b22f9d9704cde0f500b2ec2e00b135360539eaf943e90c34c2e; restoration 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c; runtime 0567e34adca21321b0a75ed26fb4deb2a15d9034dd5ba44a5ee53b4c7524a1b3.

## Native powered qualification

Linux 68e9236ffb6537c764f5b29b9e971485a9a91bfb. New default-off esp,phy-bbpll-reg4-powered-observe depends on RF-off reg4 profile. Narrow route 4 -> 204, selector ffed -> ff7d, two master0 0466 reads, selector/route inverse while powered; carry exact verified result latch through RF-off and BIAS inverse, then restore using fresh qualified reg8 reads, not replay. Full powered timing words 07000000 retained, no analog slave write in this added phase. Fixed local bounds 80/40 ms, fixed 2300 ms session preserved, extra margin reserved. PBUS and clock context verified before/after stores, uncertainty quarantined. No claim of general RF quiet or hardware-master exclusion.

Orion s31-runtime-worker-powered-bbpll-20261130: both harts returned 63 powered and unpowered (two reads each). No BBPLL mask write required for this state. All prior physical regression markers, three dwell cycles (2572/2434/2319 ms), full original 16 MiB flash digest, restored Linux and UART free passed; FINAL_STATUS=0. 61 powered cases + all previous worker cases passed optimized/ASan/UBSan (LSan disabled due to sandbox). Strict checkpatch 0/0/0 for driver and model; kernel compiled without warnings. DTB diff only new property.

SHA256: XIP cc3305318bbef72b4d7bbffc390266de2cf34dd93f1f0d06a28b800d166f6694; DTB a2ebeaa0c5c259ab05ea9feaa6dca0626367a7641f7206441e3f8b8e3db0f0b7; candidate full 7802d5c05aec8f3060e9472ebc5a1699ce250319140768316b49dac9048421bc; session 66ab15fc400cbb0d0f25ef90e8b24f00300001abc19a658319afbaa1c92d424a; owner c7095ddf58c31207daf8bc6d4a2327e9b6263837fba8ba743e02a882a90f0424; UART 496e86db02e74f11d564200e0122c00fa69406d6f499307b80370b616013c5c6; restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c; runtime 0cb0ead5dca74405826e20b39be982dd24a21fab34a6ce57bfb2a7b2472db0ed.

Next gate: powered digital ADC bit1 then bit0, reversible, only if fresh reg4 mask zero and shared ADC/SAR ownership established. Not yet native ADC, RFPLL lock, or RX.
