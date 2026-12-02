# ESP32-S31 native RX baseband and AGC bootstrap

Append `wifi-runtime-worker-rx-bootstrap.dtso` to the physically qualified
[SAR2 and XTAL stack](wifi-runtime-worker-sar2-xtal-prep.md) at Linux
`83831f8e857afca7e349d44c0f31c10bff0a0e2d` and BSP
`c9c24dcee2d06cb32b2019d6b40262b7c3dfbc3b`. The default-off
`esp,phy-rx-bootstrap-trial` property requires the SAR2/XTAL trial. The same
terminal worker proceeds only after the SAR2 branch, passive XTAL reads and
selector restoration succeed. This adds a 4 s phase reserve to the existing
guard chain and extends the opt-in dwell to 29.4 s.

The FE gain ports already belong to the exclusive `modem-fe-observe` window.
The overlay adds four exclusive resource claims.

| Resource | Inclusive range |
| --- | --- |
| `phy-rx-agc` | `0x20107000–0x2010713f` |
| `phy-rx-bb-a4` | `0x201078a4–0x201078a7` |
| `phy-rx-bb` | `0x20108004–0x2010807b` (last word at `0x20108078`) |
| `phy-rx-fe` | `0x201008bc–0x201008bf` |

The trial uses the local audit of ECO0 ROM SHA-256
`a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87` and vendor
ELF SHA-256 `04a732c4c26947bc38fd5ba48e9d0383f439350add6a3e7c320847cac5bbc496`.

1. Program the three gain data ports at FE offsets `0x848`, `0x84c` and
   `0x850` for indices 0 through 78. Verify each data port and issue each
   strobe at FE offset `0x844`, preserving bits 31:20. The control read
   flushes the write and checks the preserved upper field. The strobe may
   self-clear. The 237 data-port readbacks and 79 issued strobes provide
   no gain RAM readback. The data tuple `0x40200000, 0xe2010080, 0xfe` uses
   the experimental static ELF default `phy_param[2] = 0xbf`. Runtime vendor
   parameters may differ. The table is bootstrap data and has no measured
   or calibrated gain values.
2. Program the AGC limits/counts, saturation gains and baseband fields in
   order, with full-word readback and preservation of unaffected bits for
   masked writes. The trial requires AGC control bit 23 clear and defers
   its activation pulse until the receive-enable dependency is established.
   The final vendor OR of `0x3800` into `0x20109c18` is deferred. The
   ESP32-S31 SDK identifies that word as `MODEM_SYSCON_WIFI_BB_CFG_REG`
   without defining these bits, and the worker's existing clock and RF
   checks require the word to stay zero.

Each store requires the existing terminal ownership, clocks, PAU reset,
analog latch and PBUS checks, frequency sequencer disabled and TX/RX
inhibited. No guard values change for the new writes. A failed check
stops the sequence. `S31_RX_BOOTSTRAP_RESET_REQUIRED` reports the stage,
verified data-port and register counts, and strobes issued. A complete
digital transaction reports 237/79/23 and the terminal session still
requires external reset. A partial transaction also requires reset.

Channel 6 uses direct SDM and capacitor programming (2437 MHz nominal).
The physically observed DONE bit had no fresh edge, so actual RF lock
remains unestablished. AGC activation, RX, TX and the XTAL duty tone are
deferred. Vendor gain calibration uses RX and TX clocks and PBUS and
remains pending. The bootstrap trial has no physical qualification or
beacon capture yet.

Run `python3 experiments/s31-native-radio/test-wifi-worker-bb-clear.py /path/to/linux-s31`
from the BSP root for the exact driver sequence, injected failure paths
and earlier profiles in optimized and ASan/UBSan builds.

## Physical result — 2026-12-02

Optimized and ASan/UBSan models passed (fixed missing zero-store cases
in the test's expected-count array after the first model failure; driver
unchanged). Strict checkpatch: 0 errors, 0 warnings, 0 checks.
Incremental XIP build passed; overlay adds the opt-in and four resources.

Orion: ~/source/build/s31-runtime-worker-rx-bootstrap-20261202
XIP SHA256 fc9a902a3c0dbbfc471d375d6ac730af2977cd28036ad4aca9eb4f4b53ed76f2
DTB SHA256 2de04e9d5f2abce4151c28d965ac82ec2bab45a5a3b528ea7fccb289ebe4bd7f
Full candidate SHA256 d65e09eab3188971d74ff00bd2a947a666eabad196a8d01df2a0bbc77220b886.

S31_RX_BOOTSTRAP_RESET_REQUIRED generation=1 outcome=prepared stage=final static_param2=bf port_readbacks=237 strobes_issued=79 register_readbacks=23
All earlier stages passed, including SAR2/XTAL. RFPLL DONE observed but
not a fresh edge; no actual RF lock proof. Full original flash restored
and 16 MiB digest checked; runtime passed; UART free; FINAL_STATUS=0.
Gain RAM contents not independently read back. No gain calibration,
AGC activation, RX, TX or beacon reception qualification.

Evidence SHA256:
- session.log: 759f8ddb8d00a02ae1e6493d35e3abe8feba1b3f8163294dad53c2d600f4439b
- owner.log: f92126f3c3f23626e1630119da2a99b718d10c933dd755335f6ec255f0eda047
- terminal-dmesg.log: a6f1def0d7f8125975202e97cbbc9f2e400168be95c2b75cfacc69764c9cb4ba
- candidate.uart: 5fd83d4773fbee4829a9e98f75be6fc8e43cd62b7d41b9843772fe3a0cebb63d
- restored.log: 7e69bcbf5f8980a3f6d404a917dfed3c00e24b843044dd4ce818caae9d076982
- restore-verify.log: 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c

Tested kernel: a99147b38b6d384868303991b8c434130e6a3bf4
