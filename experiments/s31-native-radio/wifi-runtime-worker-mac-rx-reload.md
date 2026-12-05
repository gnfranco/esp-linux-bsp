# D62 MAC-on descriptor reload with RX disabled

Apply `wifi-runtime-worker-mac-rx-reload.dtso` after the complete
[D61 profile](wifi-runtime-worker-mac-rx-state.md). The default-off
`esp,phy-mac-on-rx-reload-trial` property requires D61 and its transitive
dependencies. D62 adds 2,000 ms to the MAC phase and sets the owner dwell
to 49,150 ms. The D61 checkpoint sequence and its 4,000 ms bound still apply.

The private S31 HAL audit supports the setup fields in `mac_rxbuf_init`
and a write of CTRL bit 0 for descriptor reload. The vendor append path
polls bit 0 for acknowledgment. This experiment tests that command with
an initial list and the receiver disabled. The format gate requires
`2010407c[7:0]=0` and `20104098[23]=0` (CSI disabled). The worker exclusively
claims and maps those two separate aligned four-byte MMIO words before
the first MAC clock store. It reads them in pairs, rejects unstable or
all-ones pairs, and holds their exact initial values throughout the trial.

D62 starts after all four D61 checkpoints and the terminal analog
inverse. The full joint guard covers the existing exact MAC inventory,
including the four context high words and five queues. FE remains
`00800a50`, preserving analog force-off fields `[11:10]=2` and
`[9:8]=2`. The DAC and FE TX clocks stay off, the PA/TX PBUS state and
IRQ masks remain guarded, and CTRL keeps RX enable bit 31 clear and
hardware-beacon reload bit 27 unchanged. The D62 subtrial makes no
TX, RF, power, clock, format or response-control stores.

| Attempt | Address | Baseline | Written value | Required readback |
| --- | --- | --- | --- | --- |
| 1 | `20104c68` | `0007ffff` | `000fffff` | `000fffff` |
| 2 | `20104c6c` | `00000000` | `00000004` | `00000004` |
| 3 | `20104084` | `00800000` | Full DMA handle | Exact D61 forward encoding from this run |
| 4 | `20104080` | `0005b000` | `0005b001` | `0005b000` on completion |

The D51 encoding was `00034000` for the actual handle `2f034000`.
The worker rebuilds the reference descriptors and compares two passes at
fixed CPU offsets with DMA read barriers. It places DMA write barriers
immediately before publishing the base and issuing reload. It polls at
most 16 times under the joint and format guards. Only after attempt 4,
CTRL bit 0 may vary until clear, and next, last and event may vary within
the non-all-ones domain. Success requires two stable exact disabled CTRL
reads, stable raw next/last/event pairs, another descriptor comparison,
and a final guard. No device pointer is followed and no payload is decoded.

The trial goes straight to reporting after the D62 subtrial, including
preflight refusal. There is no inverse, clock-off edge or retry after
D62 begins. Every claim and the DMA allocation stay reserved until
external reset if any MAC clock store was attempted. CPU mappings are
unmapped during reporting. A pre-clock claim or map failure releases
the claims and allows the DMA allocation to be freed.

## Log grammar

Addresses, values and pair members are eight lowercase hex digits.
Counters are decimal. A successful D62 run emits two format pairs, four
write-ahead store records, and four post-reload pairs (CTRL, next, last,
event in that order).

```text
S31_MAC_RX_RELOAD_WORD addr=%08x pair=%08x/%08x
S31_MAC_RX_RELOAD_STORE attempt=%u addr=%08x value=%08x
S31_MAC_RX_RELOAD outcome=observed|failed stage=<stage> attempted=%u verified=%u polls=%u rx=disabled armed=0 pinned=%u
```

Stages are `entry`, `alloc`, `claim`, `map`, `d61`, `preflight`,
`format`, `descriptors`, `window`, `size`, `base`, `reload`,
`poll`, `post-reload` and `complete`. Success reports
`stage=complete attempted=4 verified=4 pinned=1` and the MAC clock
summary reports `attempted=2 verified=2 restored=0`. A completed D61
observation retains its own success summary if D62 subsequently fails.

`armed=0` refers to MAC RX enable. The base store exposes the list and
the CTRL store explicitly issues reload. A cleared command bit and
unchanged descriptor bytes establish neither DMA idle nor descriptor
consumption. This experiment makes no global auto-ACK, RF or reception
claim.

## W510 D62 refusal — 2026-12-05

Both optimized and ASan/UBSan exact extraction suites passed (53 groups
each, 22 D62 cases). Native build and strict checkpatch passed. On
silicon all D61 state checkpoints and 117 joint guards passed.
The D62 pair at 2010407c was 1000000c/1000000c; CSI at 20104098 was
00280100/00280100. The low byte was not zero, so the trial refused at
stage=format, attempted=0 verified=0 polls=0 rx=disabled armed=0
pinned=1. The original full 16 MiB digest and runtime were restored.
Candidate full SHA-256:
`eccb03905631ab2d6aa9c445ce857cce844fcc50c87fffcb237881ed3a8588f9`.
Evidence archive SHA-256:
`a902da64aabd8773d37211a6d1b6ffd9258652d5685e62c2b2b97079984b14ca`.
This is a qualified refusal, not reload success. The separate
[D62.1 profile](wifi-runtime-worker-mac-rx-format.md) qualifies the
missing low-byte clear and subsequent reload.
