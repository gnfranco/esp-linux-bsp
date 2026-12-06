# D70-B2: RC_SLOW liveness — TIMG0 audit and boot preflight

Date: 2026-12-06. Status: audit checkpoint, **native liveness UNKNOWN**.
D70-B remains the last qualified native RF diagnostic. No native beacon,
RFPLL lock inference, calibration write, or new kernel binary in this step.

## Exact retained boot evidence

The earlier RTC snapshot-latch proposal remains on hold. Instead, the S31
IDF 08e0d30a74ad0bfd5a34933142b80f45619ee410
`esp_hw_support/port/esp32s31/rtc_time.c` uses the independent TIMG0
calibration branch to count XTAL cycles over RC_SLOW cycles. The IDF
constructor may reset TIMG0; it must not be copied wholesale.

Selective extraction from the existing 2026-12-02 archive, verified against
its manifest, recovered the REGI2C SPL build ELF and app binary:

- SPL ELF SHA-256
  `b2ebf25084e2a094b8c7aa28a9a73ebd3a7987cf29df982a8e5eac60b7142d14`.
- SPL app SHA-256
  `846aa459efe2a33e9f4e4a09b0a986f8c57739def0f2334dae1286155a2466d4`.
  It matches the first 39232 bytes of the exact 40960-byte D70-B candidate
  SPL span (1728 trailing bytes). Config enables S31_SPL_PERIF_REGI2C_RELEASE.
  Its harts_early_init disables MWDT0 at TIMG0 +0x48 with the protected
  unlock/relock at +0x64. This is boot-time M-mode access, not runtime
  exclusive calibration ownership. The base source is
  GrieferPig/u-boot-esp32-s31 7c053400864fbe0e8479a5ab6cebfa57441e906c,
  board/espressif/esp32s31/spl.c; BSP experimental patch 0007.
- Original flash at 0x100000 matches the lab-v1 U-Boot FIT (SHA-256
  `89434b08fc88f65a66539bae8e41e7bb884bf77667b0f2fe6b5c1f8009fbe818`).
  The retained raw OpenSBI binary (SHA-256
  `0e179f805a5272b5d3d3bbdb1fb81a79a564a5fc4b3dcb4a4f17715c8b5009fa`)
  matches the FIT payload at relative offset 948. Its code corroborates
  broad APM setup and the store of 3 to the supervisor privilege selector
  0x20504200. D70-B UART confirms the firmware active banner.
  This does not establish a specific OpenSBI source-build SHA or effective
  per-peripheral permissions after handoff.

## Register contract (pinned S31 headers and HAL)

| Address | Contract |
|---|---|
| 0x20587114 | TIMG0 APB clock bit0, reset bit1; require clock=1 reset=0. Other fields control T0/T1/WDT. Read only. |
| 0x20587118 | Dedicated calibration gate bit0, source [4:1]=8 RC_SLOW, divider [20:5]=0 (divide by one). Header default 0x11; condition on actual value, do not change clock routing. |
| 0x20504200 | S-mode privilege remap bits0/1. Effective tags and access remain distinct checks. |
| 0x2058a074 | HP_PERI1_PMS TIMER_GROUP0 permission; TEE read bit0 and write bit4. |
| 0x2058a08c | HP_PERI1_PMS HP CLKRST permission. |
| 0x205800f8 | DATE low 28 bits: 35688770 decimal = 0x02209142. Identity, not power/access proof. |
| 0x205800fc | REGCLK/ETM control. Read only. |
| 0x20580068 | CALICFG RW mask 0xffff1000: cycling bit12 (default 1), MAX [30:16], START bit31. RDY bit15 RO. |
| 0x2058006c | CALICFG1 periodic valid bit0, XTAL value [31:7] RO. |
| 0x20580080 | CALICFG2 timeout bit0 RO; timeout-reset count [6:3] RW, threshold [31:7] RW. |

Linux D70-B DT/config use the independent 16 MHz SYSTIMER, not TIMG0,
and WATCHDOG/RTC_CLASS/DEVMEM are disabled. The HP CLKRST syscon is
already mapped. No Linux TIMG0 consumer was found, but absence of a
Linux consumer is not proof of no resident firmware, LP or ETM writer.

## Discriminating next test

The first step is a read-only U-Boot handoff preflight on unchanged
original flash. Check qualified HP CLKRST, supervisor remap and
peripheral permissions, then (only if gates and permissions agree)
TIMG0 DATE, REGCLK, inactive T0/T1/WDT/interrupt state and five
CALICFG/1/2 samples with stable prerequisites. If the periodic engine
is already running, do not stop it: changing valid results with stable
RC_SLOW route can be a clue about oscillator activity at this boot phase,
not proof of native RX-window liveness. If cycling is set, do not assume
START=0 alone gives ownership.

For a native PRE measurement, use a separate default-off exclusive
resource only after qualifying native access, active power state and
continuous calibration ownership. If idle one-shot state is proven,
the IDF reference uses 1024 cycles and timeout threshold 1024 << 10;
fresh RDY without TIMEOUT, result plausibility and independent
SYSTIMER timing are mandatory. At 40 MHz XTAL, nominal 136 kHz
gives ~301176 XTAL cycles in ~7.53 ms. Restore persistent calibration
fields after verified completion; RO result/status history cannot
be restored. Do not copy IDF's forced timeout of a prior cycling
operation, change root or radio clocks, or write WDT/RTC/ETM controls.
Stop on unknown safety conditions.

## Audit and physical preflight status

Codex CLI was invoked on Linvora-dev with a 300-second timeout;
it returned 124 but left a substantive focused audit report, inspected
against the pinned source. Private audit
`d70-b2-audit/result.md` SHA-256
`0167e9a358f410efbf57d7f0888597fbec4cb7ca57ea04288dc9ccef8b66df2d`.
The report's DATE hex transcription is corrected above.
Additional exact-boot evidence
`d70-b2-audit/retained-boot.md` SHA-256
`0d3b97bb60417a87b998ee352afadf90f9e311da3636e0f4a434a4581d9341be`.

W510 `qualification-20261204/d70-b2-preflight`: first attempt stopped
successfully at U-Boot but expected the generic prompt instead of
`esp32s31> `. It timed out before the first MMIO read. No flash write
was performed; the full 16 MiB flash verify returned
`NO_FLASH_WRITE_FULL_16MIB_DIGEST_PASS`, matching the original backup
SHA-256 `552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`.
The final restored-runtime and UART-free markers have not yet been
retrieved due to pending RDC queries. The corrected prompt script
is prepared in `d70-b2-preflight2` (SHA-256
`37b0d876916f2771eb8952561d91b8a2a2fc202e3834cbee3438d81fc3f19c83`).
It must not run until the prior runtime validation is confirmed and the
UART is free. No physical liveness or preflight PASS is claimed.
