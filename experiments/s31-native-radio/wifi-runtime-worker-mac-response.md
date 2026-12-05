# D55 S31 clock-off response-adjacent policy baseline

Apply wifi-runtime-worker-mac-response.dtso on top of the complete
[D54 profile](wifi-runtime-worker-mac-tx.md), kernel 8f915a3c1d6b,
BSP 4dbe2fe, which physically observed all five sampled TX queues
invalid and disabled under clock-off (partial inventory).

## Evidence and whitelist

The two cached S31 libpp.a revisions documented by [D50](wifi-runtime-worker-rx-capture.md)
agree on hal_mac_rx_set_policy. The bounded caller in hal_init supplies
q=0..3 but the helper rejects q>2 before MMIO. The helper changes
bits 10 and 4 of d8+4*q for the first policy argument (>1 sets both,
otherwise clears both). It sets bit 30 of 004+8*q for q=1 and clears it
otherwise. For the second policy argument, 0 clears bit 6 of d8+4*q
and bit 31 of 004+8*q; 1 clears bit 6 and sets bit 31; other nonzero
sets bit 6 and carries that word into a subsequent store. The third
argument clears or sets bit 16 of 060+8*q. The two cached libnet80211.a
ieee80211_supplicant.o wifi_set_rx_policy dispatchers call the
ic_set_rx_policy wrapper with different constant tuples, including all
zero q0 and q1 alongside MAC address setup, and nonzero tuples alongside
BSSID setup and off-channel state. Scan, STA, off-channel and interface
callers establish configuration contexts, not explicit auto-response
semantics. No inference that any bit is a global response inhibit.

| Address | Read evidence |
| --- | --- |
| 20104004, 2010400c, 20104014 | Three accepted q values in hal_mac_rx_set_policy, RMW bits 30:31. |
| 20104060, 20104068, 20104070 | Same bounded helper, RMW bit 16. |
| 20104ca0 | RF-test library bb_common.o auto_ack_test sets bit 0 by RMW; tx_ack_init sets bit 1 by RMW. Production `mac_txrx_init` also sets bits 0 and 1 by RMW. Clear semantics remain unqualified. |

Both cached S31 librftest.a files (SHA256 below) have byte-identical
auto_ack_test, tx_ack_init, set_macrxfilter, clear_macrxfilter, setmacaddr
and ack_rate_tab code sections. The first ACK test sets up its rate table,
filter and local MAC, sets bit 0 at ca0, modifies RX control and polls
frames. tx_ack_init sets bit 1 at ca0. The RF-test and production
set operations provide no demonstrated inverse or basis for treating
either clear as an independent TX disable. Do not execute RF test blobs or copy the
test-mode sequence. Its descriptor/buffer accesses are not yet a proven
native Linux frame format.

- s31-radio librftest.a: 67157424e468cc1ee62a42f479941c1d41198f617eb68c85c7d3d5e9ead8781b
- s31-radio-v6.1.1 librftest.a: c76dfc7e80bdbe29dbdafe68f1a09eb18db66ca392a2d66f1c5ddb169d9a2c5a

Reproduce audit with the cached archive members and RV32 objdump -dr -j
.text.auto_ack_test / .text.tx_ack_init, plus .text.hal_mac_rx_set_policy
and .text.wifi_set_rx_policy. Compare extracted code sections using
objcopy -O binary -j and cmp. Raw proprietary disassembly remains in
the private research directory; do not publish it.

## Safety and meaning

D55 uses the same exact MAC APB-on/core-off, RX-disabled, FE force-off
and owner/lease/reset checks as D54. New stage is opt-in and depends on
D54 success; 1000 ms separate deadline, total dwell 36150 ms, retains
the caller's tail reserve. No added MMIO stores. For each of seven
whitelisted words an exclusive four-byte claim/map, guard and disabled
CTRL pair before each load, two equal non-all-ones reads, unmap/release,
then final guard and CTRL verification. Failures release the new claims
and follow the terminal reset path. D52 inverse/pin semantics unchanged.
The S31_MAC_RESPONSE_WORD records raw pairs, q or -1 and field label.
The summary records actual completed/total and outcome. Success means
only a stable clock-off snapshot. No TX/ACK, CTS, BA or trigger inhibit
is proven. No actual frames or RF quiet are established.

The public ESP32-S31 v0.6 datasheet section 4.3.2.2 identifies autonomous
MAC functions including block acknowledgments and triggered responses.
The public ESP-IDF v6.1.1 overview documents WIFI_MODE_NULL as a mode
without initialized station/AP interfaces and used for sniffing, not a
register-level explanation of TX response suppression:
https://docs.espressif.com/projects/esp-idf/en/v6.1.1/esp32s31/api-guides/wifi-driver/overview.html
https://documentation.espressif.com/esp32-s31_datasheet_en.pdf

Next priority: characterize independent TX isolation (FE force-off and
TX clocks) and the NULL-mode initialization, then a narrowly isolated
MAC-clock-only forward/inverse experiment with RX held disabled, no
DMA arm, and reset-on-uncertainty. Do not relax the global guard or
infer RF quiet from control readbacks. A true RX pass needs a qualified
response inhibit, valid synthesizer lock, finite list and shutdown,
then descriptor writeback and validated frame layout.

Run exact extracted kernel model:
    python3 -B test-wifi-worker-bb-clear.py /path/to/linux-s31

## W510 silicon result — 2026-12-04

Codex reached the 300s budget after implementing the six policy reads and
passing its preliminary model. The outer agent added the independent
ACK-test register evidence and the seventh read, documented the result,
and independently ran both optimized and ASan/UBSan extraction models:
D55 27 cases, D54 24, D53 19, D52 25, all PASS. Linvora-dev RV32
incremental build used -j2; W510 only flash, serial, and verification.

| Address | Repeatable raw value |
| --- | --- |
| 20104004 | 80000000 |
| 2010400c | 00000000 |
| 20104014 | 00000000 |
| 20104060 | 00010000 |
| 20104068 | 00000000 |
| 20104070 | 00000000 |
| 20104ca0 | 00000000 |

Further corroboration: both revisions of hal_mac_set_bssid write BSSID
low32 at 20104000+8*q and update the low16 of 20104004+8*q, with bit31
cleared before update and set afterward; hal_mac_clr_bssid clears bit31
by RMW. Both hal_mac_set_addr versions write MAC address low32 at
2010405c+8*q and high16 at 20104060+8*q, then set bit16. ic_set_mac
accepts q<=3; D55 only observed q<=2 because of the policy helper bound.
Thus q0 has two address-related flags set even before MAC clock on.
Neither clearing these flags nor ca0=0 proves global automatic response
inhibition. Fourth address context and complete TX inventory remain
unqualified.

D54 unchanged: all five sampled queues zero, c00 zero, cac=e000.
D55 outcome=observed stage=stable completed=7 total=7;
S31_MAC_RESPONSE_PHYSICAL_PASS and every preceding physical marker.
Candidate flash full digest matched before boot. Original 16 MiB
digest verified after restore; original runtime, eth0, both CPUs,
UART free, FINAL_STATUS=0. External USB storage not attached.
No MAC clock or RX enable, no RF quiet/lock/frames proven.

Candidate full SHA256:
939f7b739f9cda1f83e67adc9ee29750c3802defa78af93f16d384229b0e66a2

Original full SHA256:
552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494

Evidence archive d55-evidence.tar.gz SHA256:
1ccf99f39eb1bc4b39783d60a5dfb381fb722455cff00711d88dabfe1fdfc2e6

Private Linvora-dev: wifi-first-20261127/runtime-worker-mac-response-55.
The D56 design memo d56-clock-next.md records the cached official
CLK_CONF1 fields (FE_DAC bit21, WIFI_APB bit10, WIFIMAC bit9) and a
proposed exact, isolated clock-only forward/inverse sequence. This
design remains unimplemented and unqualified; assess TX isolation,
retain the same strict preconditions and keep RX disabled.

Kernel checkpoint: `3d2d28a2d730c92ee77880e2050515dd7130bec4`.
