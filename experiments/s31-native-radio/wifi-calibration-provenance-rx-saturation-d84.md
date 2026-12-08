# D84 — Calibration provenance and RX saturation contract (2026-12-08 UTC)

## Scope and evidence

Directed offline Codex audit (exit 0), no MMIO, build or physical
experiment. Kernel D78-B 49a9d9cbd178, BSP D83 88f17ad0c872,
SDK 08e0d30a74ad0bfd5a34933142b80f45619ee410. D82 receiving
reference ELF SHA-256 e0c28af7a4f3c3a441d3fd0f6e9bbe2e20ccfdfdfce09ffc1b9960a2cbc39a17.
D83 local archived ECO0 ELF SHA-256
a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87;
all three physical ROM ranges independently matched again.
Private audit log SHA-256
da6f75de6bf1f7e0c1d528676b0a9d8db4219424e58e612e2c842008e970dbf0.
See [D82-C](wifi-rx-gain-lifecycle-reference-d82.md) and
[D83](wifi-rx-gain-generator-contract-d83.md).

## Calibration reuse — NO-GO for native import

Pinned SDK docs/en/api-guides/RF_calibration.rst,
components/esp_phy/include/esp_phy_init.h, private registration
declaration components/esp_phy/include/esp_private/phy.h,
and components/esp_phy/src/phy_init.c.

- Public calibration struct is 1904 bytes: 4 version, 6 MAC,
  1894 opaque. NVS load checks version (ignoring bit 16),
  exact factory eFuse MAC and length. Getter returns 100.
  No separate channel, temperature, board or ECO acceptance
  check identified in the traced load/checksum path.
- SDK owner/lock controls PHY and common clocks and retention.
  NVS errors promote to FULL; deep-sleep reset may select NONE.
  With storage disabled the wrapper requests FULL.
- D82 reference has storage disabled, linked wrapper passes mode
  2 to register_chipv7_phy. No evidence that it consumes stored
  calibration data. Its passive beacon window does not establish
  RF silence during startup calibration.
- Linked NONE check at 40011160 checks the first 520 bytes with
  complemented word sum; backup/recovery copies 508 bytes of
  PHY parameter RAM from record offset 12. Archived ECO0
  equivalents 2f824018/2f824090 use 436-byte copy and 448-byte
  checksum span. Same public record size does not establish
  interchangeable private layout.
- Registration still enters RF/BB lifecycle even after recovery;
  linked BB initialization reaches RX IQ setup, loopback and
  tone path. Do not reproduce this as a native passive operation.
- Offline NVS metadata could establish record presence and
  format/MAC compatibility, not the D83 generator input,
  coefficient provenance, safe writer contract or D82 use.
  No independently documented native equivalent identified.

Do not import opaque vendor data, copy indices 75/71 onto the
native uniform bootstrap table, or run vendor calibration as an
operational Linux Wi-Fi solution. D82 marker can be retained;
no gain-memory, fresh calibration or causality proof.

## Orthogonal receive saturation candidate — NO-GO live access

The linked D82 phy_check_rx_sat at 4001292a reads aligned
201008d0[21:20] 100 times after PBUS debug entry, forced RX
power and DC-offset stimulus. Nonzero sets a history byte at
phy_param+0x1ae. ECO0 phy_iq_est_enable independently samples
the same field at 2f828a72 during estimator polling and counts
nonzero. Linked BB init calls saturation reset/configuration
before the check and again after gain programming.

This is evidence of calibration consumption, not a normal-RX
contract. Repeated CPU loads alone do not prove absence of
read-clear/latch effects. Update timing, persistent/transient
semantics, normal-RX clocks/power and concurrent PHY owner
remain unqualified. The history byte is not live saturation.

A qualified live overload witness would be orthogonal to
BRX/MPDU/DMA movement. **No safe passive reference-first test
established**. Required next evidence: S31 ECO0 normal-RX
update/access/side-effect and ownership contract for this field,
or a different causal, independently source-backed candidate.
Do not repeat DMA-zero trials nor capture more ROM bodies already
available in the matched archive.

No native beacon, RFPLL lock, new clock/power/configuration
change or functional Wi-Fi PASS. Original physical platform
remains restored from D82-C. No proprietary binaries, opaque
data, raw disassembly or upstream PR.
