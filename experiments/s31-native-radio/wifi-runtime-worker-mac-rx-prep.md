# Native Wi-Fi MAC APB and RX base trial

Apply `wifi-runtime-worker-mac-rx-prep.dtso` on top of the physically
validated no-noise RX DMA profile. Keep the DMA overlay's
`dma-noncoherent` property. The DMA-only path retains its original
timing and behavior. The optional MAC phase follows the successful RX
analog inverse and reserves an additional 2000 ms in stage 51 (250 ms in stages 48–49) in the RF worker lease.

## First physical attempt

The Orion run at `~/source/build/s31-runtime-worker-mac-rx-prep-20261202`
ended with `FINAL_STATUS=1`. The original full flash image was restored.
The worker constructed four finite DMA descriptors at `0x2f034000` with
a NULL tail and sampled all eight MAC words twice. It stopped before any
MAC writes because the previous baseline check required RX enable clear
and base zero.

| Address | Register | Both reads |
| --- | --- | --- |
| `0x20104080` | RX control | `8005b000` |
| `0x20104084` | RX base | `00800000` |
| `0x20104088` | RX next | `00000000` |
| `0x2010408c` | RX last | `00000000` |
| `0x20104c68` | RX window | `0007ffff` |
| `0x20104c6c` | RX window | `00000000` |
| `0x20104c70` | RX window | `2f000000` |
| `0x20104c48` | Event status | `00000000` |

The exact clock guard is `CLK_CONF1=0x003be5ff` with Wi-Fi APB on and
the MAC core clock off. It also checks zero modem reset and WIFI_BB_CFG
words, inactive RX clock and PBUS trials, and the FE force-off word
`0x00800a50`, which keeps TX clocks off. The terminal RC guard checks
the lease, ownership, power and prepared hardware policy, including
both physical IRQ masks.

## Next physical procedure

1. Claim and map the control/base/next/last, address-window and event
   status ranges exclusively. Read all eight words twice under the
   guard and require the exact baseline in the table, including reload
   bit 0 clear.
2. Recheck control and clear only bit 31 at `0x20104080`, matching the
   audited SDK ROM `hal_mac_rx_disable` behavior. Require two exact
   `0005b000` reads before proceeding.
3. Set the low 20 bits of `0x20104c68` to `fffff` and the low 20 bits
   of `0x20104c6c` to `4`, preserving unrelated bits. The high 12 bits
   at `0x20104c70` already select `0x2f000000`, so verify its full word
   without a store. Require two exact full-word reads of each window
   register. A different `c68` mask readback stops the trial and logs
   both samples. This base trial leaves `0x2010407c` alone.
4. Recheck the original base and disabled control, then store the
   actual coherent DMA handle and verify it twice. Recheck disabled
   control, restore base `00800000`, verify it twice and verify
   disabled control again. Pin the DMA allocation from the first base
   store until the original base and disabled control are verified.
5. Verify the unchanged `c70` and restore `c6c` and `c68` in reverse
   order, with two exact full-word readbacks for each. Verify disabled
   control at completion. RX remains disabled until the host reboots
   the platform through the existing terminal reset-required flow.

Any failed check stops the sequence and reports the stage. An uncertain
base exposure or restoration keeps the DMA allocation pinned until
reboot. A window failure before exposure or after verified base
restoration allows the DMA allocation to be freed. The terminal owner
follows its existing quarantine path. The procedure accesses event status
only for the initial snapshot and leaves reload, event clear, the MAC core
clock, TX and ACK controls untouched.

`S31_MAC_RX_PREP` reports the snapshot. `S31_MAC_RX_BASE` reports
the forward and inverse base values, control and pin state.
`S31_MAC_RX_WINDOW` reports both window samples at the last window
check, including on failure. The sentinel `ffffffff` also marks
unsampled slots. A passing run reports `stage=restored`, both forward
reads equal to the DMA handle, both inverse reads `00800000`, both
control reads `0005b000`, `pinned=0` and `armed=0`. The revised
procedure was tested in stage 49; see the result below.

## Stage 49 physical result (recovered after site power outage)

Orion: s31-runtime-worker-mac-rx-disable-20261202. The complete
session was recovered with FINAL_STATUS=1, RESTORE_FULL_16MIB_DIGEST_PASS,
RESTORED_RUNTIME_PASS and UART_FREE. The original full flash digest
was 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.

The trial reached stage=window-c6c, with disabled control
0005b000/0005b000 and window samples ffffffff/ffffffff (unsampled).
It therefore passed the c68 check but did not establish the c6c
readback, expose the DMA base, or arm reception. The elapsed time
between the analog inverse result and MAC report was about 270 ms;
the 250 ms phase deadline is a plausible cause, not a proven one.
The subsequent terminal quarantine and flash rollback completed.

Evidence SHA256:
- session.log: 1bc61a960bbb4f5eda90ad30384194f3b63a7ac37d290956c2fc4beb6436c15d
- terminal-dmesg.log: f0115199c0be0a5b9cbeca6c5775d43e80a61cde0febfd7f8993d9eeaa5a63c1
- restore-verify.log: 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c
- restored.log: bf1ca8f8319a0633c77c1c5ff40fd728a686696cdc3b29ce9959ffbce0792973

## Stage 51 timing-only retry

The MAC phase budget is now 2000 ms, and the total dwell is 33150 ms
instead of 31400 ms. No register operation or ownership guard has been
changed relative to stage 49. The worker model passed all 17 MAC
cases in optimized and sanitizer configurations, along with the full
regression. The same DTB is reused. Candidate kernel SHA256:
23a1d3dd8a2b76a13369a406d3778e69785b41c95d42a3d939cdf37f28cd0583.
Kernel checkpoint: 0ef1ce0fdd1ee583eabe73c24e7b10fd5dbf3dbf.

First attempt: TSENS raw-active qualification refused (1/8 changed
samples), before MAC RX. The original flash and runtime were restored.

Retry using exactly the same image reached the DMA base store.
All three window checks passed. The MAC core clock remained off
and RX disabled. The DMA handle was 0x2f034000, but both reads from
0x20104084 returned 0x00034000. The existing strict full-address
comparison refused the result and kept the allocation pinned until
reset. No RX was armed; no packet or RF lock was established.

Observed:
- S31_MAC_RX_PREP stage=forward-readback sampled=8
- S31_MAC_RX_BASE forward=00034000/00034000
  inverse=ffffffff/ffffffff ctrl=0005b000/0005b000 pinned=1 armed=0
- S31_MAC_RX_WINDOW readback=2f000000/2f000000
- RESTORE_FULL_16MIB_DIGEST_PASS, RESTORED_RUNTIME_PASS, UART_FREE
- FINAL_STATUS=1

The readback is consistent with a low-address field and a separate
high-address window at 0x20104c70, but this is not yet a confirmed
hardware contract for the base register. The next experiment must
establish the exact implemented mask, account for the original
0x00800000 value, reconstruct the DMA address under the verified
window, and validate the inverse without arming RX. Do not silently
relax the full-address check.

Retry evidence SHA256:
- session.log: 1bc61a960bbb4f5eda90ad30384194f3b63a7ac37d290956c2fc4beb6436c15d
- terminal-dmesg.log: 588674c97c0bf3d871abcff68406a3aec7419d19624bdd0db6b2bba8cb0229cf
- restore-verify.log: 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c
- restored.log: 2b1ee01bf23476bb7ff46ab1f32a39f7e1756e6ce179327aac7d6eb3f79f3fee
- owner.log: 334f1e8e7845227f44c5e3b860ba8a7c6e7cd8c16c9b30ce59fc124b5aad0fcd

Stage 51 is a partial physical result and experimental checkpoint,
not a passing MAC RX or Wi-Fi driver. The Orion bench is being retired.
