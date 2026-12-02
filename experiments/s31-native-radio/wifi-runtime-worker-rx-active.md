# ESP32-S31 native RX clock and AGC observation

Append `wifi-runtime-worker-rx-active.dtso` to the physically qualified
[RX bootstrap stack](wifi-runtime-worker-rx-bootstrap.md). The starting
Linux revision is `a99147b38b6d384868303991b8c434130e6a3bf4` and the
BSP revision is `7aef4c3179ad304bd6a57633c23e178168a7c000`. The overlay
adds only `esp,phy-rx-active-trial`, which requires the bootstrap profile
and its existing resource claims. The worker enters observation only
after the bootstrap reports 237 gain-port readbacks, 79 issued strobes
and 23 register readbacks.

## Register sequence and bounds

| Step | Register | Required transition |
| --- | --- | --- |
| RX clock on | `0x20100890` | `00800a50 → 0080ca50` |
| AGC enable | `0x20107030` | Saved full word → saved word with bit 29 clear |
| AGC activation | `0x2010702c` | Saved full word with bit 23 clear → bit 23 set → saved word |
| Observation | FE and AGC control words | Two guarded control samples separated by a requested 20–21 ms sleep |
| AGC restore | `0x20107030` | Enabled word → saved full word |
| RX clock restore | `0x20100890` | `0080ca50 → 00800a50` |

The RX clock selector and AGC pulse follow the local ECO0 ROM evidence
for `phy_set_rxclk_en` and `phy_enable_agc`. Both FE words retain
bits 11:8 at `0xa` and bits 17:16 at zero. The active word is admitted
only after a guarded store and two matching readbacks. While active,
the frequency guard still requires stage 3 (`FE+0x1c = 80040000`,
`FE+0x28 = 0`), and the PBUS guard still requires the exact restored
workmode words. The existing terminal checks cover the live grant,
both CPUs, analog and power context, BB configuration and PAU reset.
All six writes have full-word double readback. The trial reserves 250 ms,
including its inverse, and increases the profile dwell to 29.65 s.
The checks reject an expired lease or phase, including after a late wake.

The final activation marker is
`S31_RX_ACTIVE_RESET_REQUIRED generation=<n> outcome=restored stage=final clock_verified=2 agc_verified=2 pulse_edges=2 samples=2 agc_gate=<saved>/<enabled> agc_ctrl=<saved-low>`.
The gate word may already have bit 29 clear at entry, in which case both
logged gate words are identical. The high pulse word is the logged low
word OR `00800000`. The marker follows `S31_RX_BOOTSTRAP_RESET_REQUIRED`
and precedes `S31_MASTER_TERMINAL_RESET_REQUIRED` on success. A failure
reports `outcome=failed`, the stage, and the counts completed before the
failure. The terminal owner requires external reset in either case. An
uncertain transition stops further stores and pins the resource claims.

## RF limits

The [FE gate audit](../../docs/esp32s31/NATIVE-WIFI-FE-GATES-20261128.md)
covers the modem FE clocks. The
[force-off audit](../../docs/esp32s31/NATIVE-WIFI-WORKER-FE-OFF-20261129.md)
qualifies a shared TX/RX force-off and release sequence. The local
`phy_pbus_xpd_rx_on` evidence describes debug-mode analog overrides
without a qualified TX inhibit for that sequence. This trial retains both
analog force-off controls and leaves PBUS in workmode. MAC/BB enable,
automatic ACK, tones, noise-floor setup and gain calibration are outside
the write set. The observation measures control state only. The previous
channel 6 programming still has stale RFPLL DONE and unverified LO lock.
Analog receive, signal capture and first beacon reception remain pending.

Run the exact worker model from the BSP root. The script runs optimized
and ASan/UBSan builds and covers the previous profiles, the active
sequence, failed readbacks, TX clock drift, grant loss and expiry.

```sh
python3 experiments/s31-native-radio/test-wifi-worker-bb-clear.py /path/to/linux-s31
```

## Physical result — 2026-12-02

Optimized and ASan/UBSan models passed nine active cases and earlier
profiles (leak detection disabled). Strict checkpatch 0/0/0.
Incremental XIP build passed; only the RX active opt-in added to DT.

Orion: ~/source/build/s31-runtime-worker-rx-active-20261202
XIP SHA256 e07c4379c7c85fde3a8b32938b2e09584a1073ad680699e268661c33e5ab895d
DTB SHA256 272bedb203b8306c1eb40e4bc50624334dea1adedb4ae2d508fef8789e43c0f1
Full candidate SHA256 e28ff2c2aeee80c50dc2c1c174ec7f1de046becdb051c8f30a33a6b70cd3c72e.

S31_RX_ACTIVE_RESET_REQUIRED generation=1 outcome=restored stage=final clock_verified=2 agc_verified=2 pulse_edges=2 samples=2 agc_gate=c3c4bef5/c3c4bef5 agc_ctrl=32404ffe
AGC gate bit29 already clear; pulse and exact clock forward/inverse
readbacks passed, not evidence of an AGC disable-to-enable transition.
TX clocks and analog force-off controls unchanged; no signal measurement.
All preceding stages passed; RFPLL DONE still not a fresh edge.
Full original flash digest verified; restored runtime passed; UART free;
FINAL_STATUS=0. One physical cycle, no physical fault injection.

Evidence SHA256:
- session.log: b3ea604ddc54771e8e9bc40355886cd98fd431137291ae0bf8c0c78a8d1ee1f6
- owner.log: 109b34ad18dfef1a5b2169946e6e2437bb2c35a35b3d4afcc782a0fd8fc43a00
- terminal-dmesg.log: 0cc4fa734ddc6c34575e6218825ed4b65f46d1091557645dd17a55a379028613
- candidate.uart: b7c4e296c2da25c553acd9ec792edcb435c053c773b3c71e90fe75331ebb2f30
- restored.log: dd15883f8702b63acb16e4ba21dc8faa3689f5f2d193a3fa9a1f1fbbc855ff9b
- restore-verify.log: 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c

Tested kernel: 4d07002c754cc5c6cb3bac8da9a2001c44e34546
