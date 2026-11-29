# Fixed idempotent BIAS write trial (software qualification)

Linux candidate ae5b3e0dd956ad638365ab87c25588ecc32cc8b7; BSP parent 8ebdf9402d9673dcdb065b779c78a847f0c98b40.
Prior BIAS read physical qualification measured both bytes 0x77.
Pinned vendor libphy.a SHA256
116c7c3a55e2ddfd7937edad2667b5d64717f1967519a0201ca6354246f0b1a2.
Vendor phy_bias_reg_set writes 0xaf then 0x7f to slave 0x6a
regs0/1, but field semantics and analog effects remain unknown.
This trial intentionally writes only the unchanged 0x77 bytes;
it does not establish that the vendor values are safe or reversible.

New mutually exclusive default-off esp,phy-bias-test profile
replaces esp,phy-bias-read in a clock-pair-based DTB. It admits
fixed ioctl after BIAS_READ; checks fresh baseline, then each
fixed store followed by independent double reads of both bytes.
Requires exact write echo, full grant and bounded deadlines;
any uncertain result quarantines, no replay. Final BBPLL latch
must match baseline and selector returns to 0x2d. No PMU low
nibble write, no new RF grant or vendor ROM continuation.

Codex timeout 300s exit 124; independent final build PASS.
Strict checkpatch 0/0/0; ten model groups normal and ASan/UBSan
PASS including trial success and injected faults. Prior bias-read
application rebuilt byte-identical. New guard links 122 ROM
assignments, RF_EXECUTION_ALLOWED=false.
Kernel XIP 4261580 bytes SHA256
475fa36f6a015060efffb9061d87ae52e6d377674778dd8cf8adf85b5d47b22c.
DTB 12272 bytes SHA256
c323e59753588f1daeb6a0d8a687ab8b8a00dc2b0b8a37fa124bbcc645aa6763.
Guard gzip SHA256
eee567d27065a2f9f17d3f64a4213253dad5c060cdfd399a5987076f7b9dd062.
Private artifact directory linvora-dev runtime-worker-bias-trial-01.
Physical trial NOT performed. Orion prior image stable and UART free.
Next: qualify both-hart command/echo/readback, expiry and full rollback.
Even unchanged readback alone cannot prove a slave applied the write.

## Physical qualification (Orion)

Linux ae5b3e0dd956 / BSP 2bc8cef. Candidate hashes
and baseline five slots and exact rollback spans verified.
Both hart-pinned sessions passed prior read-only BIAS and
new fixed write trial: 0x77 to each of regs0/1 of slave 0x6a,
with exact command echo and independent double readback of
both bytes before and after each store. Four store commands
and all subsequent verifications passed; both generations
ended with reg0=77 reg1=77 ctrl1=00c10866. This qualifies
idempotent command path only; unchanged readback cannot
prove that the slave applied a write or changed analog state.
Dwell 1111/1112/1010 ms; cumulative SAR 3733/7399/7740.
Prior FE/BB/BBPLL, handoff, PM veto, clean detach and expiry
checks passed; candidate rc=0, RF_EXECUTION_ALLOWED=false.
No vendor bias values, PMU reserved write or RF calibration.
Rollback exact two spans and five slots verified, restored
Linux RV32 SMP and eth0 present, log screen no matches,
UART free and FINAL_STATUS=0.
Evidence archive SHA256 d6be88b27452e4c9e46421c670d1a88b6150c2d935f02726ab62c1576bb6d127.
Private copies checksum-verified on Orion and linvora-dev.
Next gate: review documented or vendor-supported semantics
and reset/reversal contract for reg1 bit3 (0x77->0x7f),
then an isolated bounded reversible transition if justified.
Reg0 vendor value and PMU reserved bits remain unqualified.
