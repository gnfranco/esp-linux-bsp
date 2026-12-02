# S31 finite RX capture — offline stage 50 (2026-12-02)

This is a host-side experiment, not an armed receive profile. The Orion
site lost electrical power during stage 49. Its physical result and full
flash restoration are unknown. Do not start another bench run until the
original full flash digest and Linux runtime have been recovered.

Stage 49 remains unchanged: xipImage SHA256
`a70408075bcb73ee3a62a7eab2c625e10c09ea9a1c2c825145929c79dffbc63b`;
DTB SHA256 `812cbd84d3788720fe2a7aeaa783fd6f45d5af0e4efc6e793ad19583271ef99b`.
No stage 50 kernel binary is claimed. No MAC clock, RX-enable, RF or
TX writes are introduced.

## Capture contract

`decode-wifi-rx-capture.py` accepts two copies of the same **already
quiesced**, finite 8,912-byte DMA allocation. The base is the actual
DMA handle, not a guessed address. The format is the four contiguous
12-byte descriptors followed by four contiguous 2,216-byte buffers
from the qualified allocation profile. The decoder compares the two
snapshots, checks the exact allocation range and fixed descriptor
geometry, extracts raw ownership, length and unknown flags, and never
dereferences hardware-supplied pointers. Owner-clear is only a
completion candidate pending validation on silicon. It does not imply
that the device is idle or that the remaining buffers may be freed.

Without an explicit frame layout it reports descriptor metadata only:

```sh
python3 decode-wifi-rx-capture.py snapshot-a.bin snapshot-b.bin --base 0x2f034000
```

Once the hardware prefix and FCS semantics are established, supply
the **verified** frame offset and FCS policy. Do not scan for a frame
signature at arbitrary offsets. FCS-present mode verifies CRC32 against
the little-endian trailing FCS; FCS-absent mode only identifies a
structural candidate. The parser bounds every element and reports
BSSID, transmitter, SSID, DS channel when present, TSF and sequence.
Hidden SSIDs are permitted. Both modes explicitly report that actual
hardware completion and RF reception have not been proven. If a
future hardware record differs from the finite descriptor model,
retain the raw evidence rather than weakening the checks.

Run synthetic regression:

```sh
python3 -B test-wifi-rx-capture.py
```

The 13 test methods cover initial ownership, valid beacon and FCS,
hidden SSID, missing FCS, incorrect pointers and lengths, invalid
offsets and ranges, inconsistent snapshots and malformed management
frames. The synthetic prefix in the tests is NOT a hardware offset.

## MAC policy evidence available in the cloud

Two cached S31 libpp.a revisions have SHA256
`1fe72c9b13813c30b5016055e2d3f374fd82a05fdab4d56aefcc7ea82d51dfec`
and `7d64d8c2287d303b0dbe7fa66869d14a5ce604380ab6f1736e619e92a0e5d2e2`.
The corresponding code sections match byte-for-byte for
hal_mac_rx_set_policy, hal_mac_set_rxq_policy, hal_mac_txq_disable,
hal_sniffer_enable and hal_sniffer_rx_set_promis. This corroborates
the earlier Orion ECO0 register audit; these are not the exact
SDK 08e0d30a archive, and matching instructions alone do not prove
register behavior or absence of automatic responses.

| Register | Corroborated field operation |
| --- | --- |
| 0x201040d8 + 4*q, q=0..2 | RX policy bits 10,4,6; RX queue policy bits 8,1 |
| 0x20104004 + 8*q | RX policy bit 30 depends on q=1; bit 31 is argument-dependent |
| 0x20104060 + 8*q | RX policy bit 16 is argument-dependent |
| 0x201040e4 | Sniffer sets bit 17 and clears mask 0x38f |
| 0x20104c40 | Promiscuous selector 0 changes bit 2 |
| 0x201040fc, 0x20104100, 0x20104108 | Selector 1 applies filter masks; not an ACK guarantee |
| 0x20104d70 - 16*q | TX queue disable clears bits 31:30; full queue count not established |

For RX policy argument 2, the audited branches distinguish zero
(clear bit 6 and bit 31), one (clear bit 6, set bit 31) and other
nonzero (set bit 6 without that bit-31 store). Do not attach semantic
names such as auto-ACK to those bits without the actual caller contract.
Do not enumerate TX queues using a guessed upper bound.

## Next hardware dependency

1. Recover stage 49 evidence and restore the baseline image; do not
   infer its result from the interrupted session.
2. Keep the MAC clock off and read only independently justified,
   exclusively claimed MAC policy and TX queue windows. Determine
   queue count and confirm the independent hardware response inhibit.
3. The current prepared clock journal requires exact CLK_CONF1
   0x003be5ff. Enabling bit 9 (WIFI_MAC) needs a distinct, bounded
   transition state and inverse, not a globally relaxed guard.
   Retain WIFI_APB, exact power/reset checks, both CPUs, IRQ masks,
   RX disabled, and FE TX clocks off. No vendor firmware execution.
4. Only after the clock and response-inhibit prerequisites are
   qualified, arm the finite list, observe receive progress, stop
   reception and confirm quiescence. Until shutdown is established,
   pin the allocation through the terminal reset-required path.
   The host decoder is ready for post-quiescence snapshots.

Physical LO lock, RF quiet, descriptor writeback, metadata layout,
automatic response suppression and beacon reception remain unproven.
