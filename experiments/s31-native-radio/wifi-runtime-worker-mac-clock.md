# D56.1 S31 bounded terminal MAC core clock control

Apply `wifi-runtime-worker-mac-clock.dtso` on top of the complete
[D55 profile](wifi-runtime-worker-mac-response.md). The default-off
property requires D55 and runs only after successful D52–D55 stages in the
same lease. D56.1 adds 7000 ms, for a 43150 ms session, and preserves the
upstream tail reserve. Three stores target MODEM_SYS CLK_CONF1 (+0x14).

| Phase | Exact CLK_CONF1 | Change | Exact cAC pair |
| --- | --- | --- | --- |
| 0 | 003be5ff | D55 baseline | 0000e000/0000e000 |
| 1 | 001be5ff | FE_DAC off | 0000e000/0000e000 |
| 2 | 001be7ff | WIFIMAC on | 00000000/00000000 |
| 3 | 001be5ff | WIFIMAC off; DAC remains off | 00000000/00000000 |

The cached official ESP32-S31 modem_syscon_reg.h (pinned 81f7f880171e,
SHA256 12dac8bcb6a0db17ce9fcdbd0f11a6a2deb72eba960dca91b588fe8e442c45c5)
defines FE_DAC bit 21, WIFI_APB bit 10 and WIFIMAC bit 9 as R/W.
WIFI_APB stays on. The qualified TX/RX force-off word remains 00800a50.
The existing exact FE, powered analog, PMU, TSENS, SAR, owner and
PREPARED checks remain prerequisites. Neither the convenience FE clock
helper nor the sampled words establishes RF quiet or global TX/ACK
inhibition.

Each phase samples CLK_CONF1 twice and checks the prepared journal
against that phase's exact word. The store attempt is journaled before
issue. MAC read whitelist and required endpoint pairs:

| Address or addresses | Exact word(s) |
| --- | --- |
| 20104080, 20104084, 20104088, 2010408c | 0005b000, 00800000, 0, 0 |
| 20104d70, 20104d60, 20104d50, 20104d40, 20104d30 | 0 each |
| 20104c00 | 0 |
| 20104cac | e000 in phases 0–1; 0 in phases 2–3 |
| 20104004, 2010400c, 20104014 | 80000000, 0, 0 |
| 20104060, 20104068, 20104070 | 00010000, 0, 0 |
| 20104ca0 | 0 |

RX words reuse the D52 claim; each other word is separately claimed.
Both samples must agree and exclude all-ones. A stable cAC-only difference
with MAC on permits only the guarded immediate MAC-off edge. Only the
measured transition to zero, with all phase-3 guards and words exact,
qualifies this terminal experiment. No DAC restore, no cAC store, no
RX enable/DMA arm, no analog or MAC register store, no vendor radio
blob execution. After any clock store, claims and DMA stay pinned
until reset; do not replay through an expired lease or lost grant.

## W510 silicon results — 2026-12-04

Original D56 (four-store proposal, DAC restoration) failed qualification:
the cAC transition persisted on MAC-off, preventing the DAC restore.
Original full 16 MiB flash digest and Linux runtime restored; evidence
retained separately in runtime-worker-mac-clock-56/w510-evidence.
D56.1 intentionally accepts only the observed cAC transition and leaves
DAC and MAC clocks off at the terminal endpoint. Cached HAL init/deinit
touches the cAC bits, but their precise semantic contract is not established.

D56.1 model: 29 MAC clock cases in both optimized and ASan/UBSan runs;
all preceding extracted regressions passed. RV32 -j2 build on Linvora-dev.
W510 physical: all 72 register pairs and three exact clock edges matched.
Terminal log:

    S31_MAC_CLOCK_RESET_REQUIRED generation=1 outcome=observed attempted=3 verified=3 restored=0 cac_changed=1
    RX MAC base uncertain: DMA allocation 0x2f034000 pinned until reboot
    S31_MASTER_TERMINAL_RESET_REQUIRED generation=1 stores=2 ana18=2900e448

S31_MAC_CLOCK_PHYSICAL_PASS and all prior physical markers.
Candidate verified before boot; original full flash verified after restore.
RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE,
FINAL_STATUS=0. Restored Linux has eth0 and CPUs 0-1 online; USB root
present, external storage not attached/tested.

- xipImage SHA256: 31bf9816187f7e8cea31ff54a7aa0ed2d10a3f542839cc5ddfad959740131bb9
- Candidate full SHA256: f18dd85e3f0d0eb85f1fc8b27c348ff35ecce40fa6ea00378a6d1208c8bc6731
- Original full SHA256: 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494
- Evidence archive d56-1-evidence.tar.gz SHA256: ac802da0b6ffb790984a94da0bed1d0e920c53f9261fc4dfeb2b3c98f6ebb3ff

Private Linvora-dev: wifi-first-20261127/runtime-worker-mac-clock-56-1;
all extracted evidence manifest entries independently hash-verified.
Run exact worker extraction model with
`python3 -B test-wifi-worker-bb-clear.py /path/to/linux-s31`.

Next: audit address/response inhibition and RX list activation from
first-party HAL artifacts before any new writes. Physical PHY lock,
RF quiet, automatic response suppression, RX descriptor completion and
beacon reception are not established by this test.

Kernel checkpoint: `3096d2a0d516400157d70a8cde1fa237d7fa8429`.
