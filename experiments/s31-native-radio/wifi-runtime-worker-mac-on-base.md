# D58 S31 MAC-on RX list base trial

Apply `wifi-runtime-worker-mac-on-base.dtso` after the complete
[D57 survey profile](wifi-runtime-worker-mac-rx-survey.md). The default-off
`esp,phy-mac-on-base-trial` property requires D57 in the same lease.
The starting point is D57 kernel `dc00637a28ed`, BSP `eed680c`,
with physical PASS and verified original flash and runtime rollback.
See private evidence under `runtime-worker-mac-rx-57`, including
`d58-decision.md`, `physical-pass`, and `w510-evidence`.

D58 retains the D56.1 7000 ms phase deadline, 43150 ms session dwell,
tail reserve, and existing userspace timeout. Its additional work is
bounded to four observation checkpoints and two MMIO stores with no
polling or added delays. Each checkpoint uses the full clock guard and
requires CLK_CONF1 `001be7ff` with MAC on and DAC off.

Each checkpoint checks all 18 exact D56.1 phase-2 words except for the
explicit staged BASE value, all nine exact D57 survey pairs, and the
D52 c68/c6c/event pairs `0007ffff/0/0`. It reuses the existing claims
and mappings, including c70 `2f000000`. RX CTRL stays `0005b000`
with enable and reload clear. The CPU pointer and bus address come
from the same identity-mapped coherent allocation of four 12-byte
descriptors and four 2216-byte buffers, with a NULL tail. A coherent
read barrier precedes two independent descriptor snapshots at every
checkpoint. Each must match a freshly generated finite list byte for
byte. The worker does not read the payloads or modify the DMA allocation
during D58. The observation journal is separately allocated before
entering the clock trial, avoiding a large kernel stack frame; failure
to allocate it refuses the trial before the first clock or base store.

1. Qualify the exact original BASE pair `00800000/00800000`.
   Publish the descriptor contents with `dma_wmb()`, recheck the full
   guard, record the attempt and write the full DMA handle once to
   `20104084`.
2. Require duplicate full-handle readback, or the exact
   [D51 silicon tuple](wifi-runtime-worker-mac-rx-prep.md) of handle
   `2f034000`, raw base pair `00034000/00034000` and c70 pair
   `2f000000/2f000000`. Recheck the accepted raw encoding and all
   observations independently before the inverse. Journal and store
   the original full word `00800000` once.
3. Require an exact original pair and the complete final checkpoint
   before proceeding to the D56.1 MAC-off edge. Check the original
   phase-3 endpoint. Pin DMA and claims until external reset even
   after success.

Any D58 failure at the clock-on stage stops the sequence before further
stores or the MAC-off edge. Keep DMA and claims pinned through the
terminal quarantine. A failed phase-3 endpoint also retains the pin.
The trial leaves RX unarmed. The sampled zero RX end-state and event
words establish disabled-stage observations only. This experiment
establishes no DMA operation, frame reception, TX or automatic-response behavior.

Logs include `S31_MAC_ON_BASE_STORE` for journaled store sequence,
`S31_MAC_ON_BASE_CLOCK`, `S31_MAC_ON_BASE_WORD` and
`S31_MAC_ON_BASE_DESC` for checkpoint pairs and descriptor checks,
and `S31_MAC_ON_BASE` for outcome, attempted/verified counts,
encoding, qualifying raw base and `armed=0`. Checkpoints 0 through 3
are before forward, after forward, before inverse and after inverse.
A software success requires two verified stores and a verified D56.1
phase-3 endpoint. D58 physical qualification is recorded below.

## W510 candidate qualification (2026-12-04)

The full model completed with status 0, including 24 D58 cases in
both optimized and ASan/UBSan builds and 98 PASS records across the
regression (49 groups in each of two configurations). Codex reached its 300 s timeout; subsequent independent
review corrected the unstable-read injection and a stack-size warning
by moving the checkpoint journal to temporary heap memory. The final
RV32 incremental XIP build was warning-free and strict checkpatch
reported 0 errors, 0 warnings, 0 checks. The decompiled DTB diff
contains only the new default-off D58 property.

- xipImage SHA256: 8836742862033b41ab2e2fad916c45800fa7753382fb9e1bea964e3da55bd0e4
- DTB SHA256: 4bd26a74046886babf2bd56b818fa07090da27f1a803b20cc5898c9a65ed221c
- Full candidate SHA256: ebafa355d46bb45dc887ccf21f826d923f032236fb4bb00c7838acd867c0e187

The W510 host validator reported S31_MAC_ON_BASE_PHYSICAL_PASS and
MASTER_TERMINAL_CAPTURE_RC=0. Baseline and candidate full-flash
digests matched. The observed handle was 2f034000. Both forward and
inverse stores to 20104084 were verified, with forward raw base
00034000 and the independently sampled c70 2f000000. All four
checkpoints returned 001be7ff twice, 120 exact matching MMIO pairs
in total, and checked=1 match=1 for the descriptor bytes. The base
was restored to 00800000, RX CTRL remained 0005b000, RX next, last,
end and event status remained zero. The terminal result was:

```text
S31_MAC_ON_BASE outcome=restored attempted=2 verified=2 encoding=d51-observed raw=00034000 armed=0
S31_MAC_CLOCK_RESET_REQUIRED generation=1 outcome=observed attempted=3 verified=3 restored=0 cac_changed=1
```

This confirms the controlled MAC-on list pointer transaction and
unchanged descriptor contents, not DMA reception, RF lock, a valid
frame, complete TX queue inventory or independent global response
inhibit. The successful terminal path retains the DMA and claims until
external reset. The original host flash rollback is verified separately.

## Rollback and private evidence

Full original 16 MiB flash digest verified:
`552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`.
Restored Linux boot, CPUs 0-1 and eth0 confirmed; UART free.
`FINAL_STATUS=0`. All 14 evidence files in the private archive were
independently hash verified on Linvora-dev. Archive SHA256:
`120310991439e310b793950843d8332ed6afcfbdf11b1e37d27080bf8b02d77d`.
Private evidence: runtime-worker-mac-rx-base-58/w510-evidence.
Tested kernel: `fc83d6e5afcfc8a294abbae15188167bc00900c1`.

The next joint RX analog/MAC-on qualification must retain disabled
RX and TX-chain protections; see private d59-decision.md. Do not
claim first beacon or publish a PR from D58 alone.
