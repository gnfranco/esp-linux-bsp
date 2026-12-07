# D70-B2 — guarded periodic TIMG0 native RC_SLOW liveness

Kernel 1f29a141523a9f9c5cbaad467741c77c5c4592df, base BSP e77f6b36899c1f7fd1be08226b3cd9b6da8a90f0.

## Scope and source contract

D70-B2 uses a default-off opt-in requiring the D70-B LP-root diagnostic. Four exclusive read-only resources: TIMG0 0x20580000/0x100, TEE supervisor 0x20504200/4, HP_PERI1 PMS self 0x2058a098/4, timer permission 0x2058a074/4. The existing HP CLKRST regmap checks the active dedicated RC_SLOW clock /1. No additional MMIO writes. The D68 17-word vector is unchanged. See [D70-B2 audit](wifi-runtime-worker-rc-slow-d70b2-audit.md), [prior native checkpoint](wifi-runtime-worker-timg0-d70b2-checkpoint.md).

TIMG0 periodic calibration already runs from retained boot. Five result reads spaced 8 us with phase/deadline guards and bracketing access/config vectors. Require VALID, reserved bits clear, count 182..500, exact CALICFG2 with TIMEOUT clear. Require the exact configuration except S31 CALICFG.RDY (RO bit15, pinned ESP-IDF 08e0d30a74ad0bfd5a34933142b80f45619ee410, components/soc/esp32s31/register/soc/timer_group_reg.h, TIMG_RTC_CALI_RDY). Preserve raw RDY in evidence; all other 31 CALICFG bits and all other words exact. A changed valid count demonstrates independent RC_SLOW edges at TIMG0, not clock delivery at WIFIPWR or RFPLL lock, nor a Wi-Fi frame.

After two repeatable pre-RX SAR2/XTAL refusals, a separate default-off failure-only inverse guard diagnostic records boundary, store attempt and prior authorized read/expected values, signed post-failure time slacks; no extra MMIO or relaxed timeout. Original 400 ms budget unchanged. The diagnostic run completed SAR2/XTAL and reached RX; PRE 263/264 valid with movement, POST_RX valid static 263; POST_WINDOW refused solely at dynamic RDY 0x11000->0x19000, trailing fields unsampled. Corrected collector/decoder mask only bit15 and retain all intended trailing reads. See earlier checkpoint and evidence notes for aborts; both original safety recovery and the later diagnostic recovery passed.

## Qualified native result

| Phase | CALICFG1 counts | Raw count movement |
|---|---|---|
| PRE | 262/264/263/264/263 | yes |
| POST_RX | 263/263/262/262/264 | yes |
| POST_WINDOW | 263/263/263/262/263 | yes |

15/15 valid, all access vectors 3/11/11/921/11, exact config baseline including CALICFG2 ffffff98, no timeout. XTAL 40 MHz implies approximate 151.515..152.672 kHz; no requirement that the selected branch be used by modem yet. PRE sample interval 110326711500..110326763375 ns; POST_RX 110852716375..110852768250 ns; POST_WINDOW 111229163000..111229215000 ns. All full bracketing guards valid. D70B2_TIMG0_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED. D68/D70A/D70B read-only checks passed, route 0/gate 4, LOCK_UNKNOWN. No native frame, zero changed descriptors/buffers, 200000 us requested, 571349 us worker elapsed; disabled verified, analog restored and pinned.

## Software QA and provenance

All builds, Codex CLI, model/parser tests on Linvora-dev. W510 physical bench only. Focused extracted 10-case SAR2 inverse, optimized/sanitized TIMG0, D68/D69/D70, all synthetic parsers, 116 legacy model markers, git diff --check and strict checkpatch (0 errors/warnings/checks); incremental RV32 XIP build PASS. XIP SHA 480826ccd9b840dc2ce9e7a10bec3835425a56a1b234268ee6c431963f193e52; DTB padded sha 58ee0fec91e8123922e29a46738984477c49ed0b1acdec86a1a93344a71966cc; kernel span c4580d82c46da6df35b97dd65496e700aeb5c32f5d6a7a26e2e3b8033b4baeee; full candidate f9aeb2219884d5553d32568e5eec63a5776b5683b70b25edeba6195f0ee49906; package c3ac9ca91dfbff707f6cdf0abc984282785fffee80ebca4e5f9272efb368f549, 3775-byte bsdiff, independently reconstructed/verified at W510.

## Next

[D71 route audit](wifi-runtime-worker-wifipwr-route-d71-audit.md): select only WIFI_LP_CLK_CONF[0] while both WIFIPWR and COEX gates and force bits clear. Pre-selector RC_SLOW movement and stable masks required; source selector and gate trials separate, exact inverse before teardown. Clock delivery remains unproven, no frame claim. No upstream PR.

## Physical evidence and recovery

Independent channel-7 RF witness 1607 beacons, zero packets dropped. Original full 16 MiB flash digest 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494 verified; RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE, FINAL_STATUS=0. Final evidence archive SHA-256 ace458547bb93ba2ded7f0efa3ec581125c80044767d7b6054a538ce28fc5265. All 27 manifest files reverified Linvora. Independent validator reproduced all counts and LIVE_OBSERVED. Private W510 qualification-20261204/d70-b2-rdy, Linvora research d70-b2-rdy/evidence. Prior diagnostic run evidence SHA a70cb4d5bba7cb1dd130b3bcecb3b5ab5adba3d7f27c225cc584fc7f927b4e2c, 27 verified, 2302 independent beacons zero drops; original restored, FINAL_STATUS=1 due RDY guard. Prior failures remain documented in checkpoint. The failed run does not establish a hardware timeout cause. This is diagnostic and oscillator-liveness PASS, not Wi-Fi reception.
