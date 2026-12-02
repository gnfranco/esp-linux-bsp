# ESP32-S31 passive RX DMA preparation

Starting revisions are kernel `5f9f4080f1e8a402dac3e125de9f839cef3a71b5`
and BSP `332b9976caede5ea4bfd9c3ac5425bd79d018ebc`. Append
`wifi-runtime-worker-rx-dma-prep.dtso` to the physically qualified
[analog-only stack](wifi-runtime-worker-rx-analog.md). The property
`esp,phy-rx-dma-prep` requires `esp,phy-rx-analog-trial` and
`CONFIG_DMA_GLOBAL_POOL=y`. The driver rejects combining it with
`esp,phy-rx-noise-trial`. Use the same terminal worker operation.

After RX bootstrap and before entering the analog observation window,
the worker sets a 32-bit DMA mask and requests 8,912 coherent bytes on
the physical Wi-Fi platform device, rather than the synthetic root owner
(which has no configured DMA mask). The worker mutex protects this
synchronous operation against completion of detach. This board uses the reserved `shared-dma-pool`
at `0x2f030000..0x2f06ffff` with `linux,dma-default` and `no-map`.
Linux RAM starts at `0x50000000`. The worker requires the noncoherent
direct DMA path and checks both bounds of the returned DMA allocation
and their identity translation to physical SRAM. The first 48 bytes hold
four descriptors, followed by four contiguous 2,216-byte buffers.
The builder checks alignment, containment and disjointness of the
descriptor and buffer ranges before emitting any words.

The ECO0 layout is three little-endian 32-bit words. Word 0 is
`0x822a08a8`. Size [13:0] and initial length [27:14] both encode 2216
(vendor size `0x8a4` plus four), owner is bit 31, and bits 30:28 are clear.
Word 1 is the full buffer DMA address and word 2 is the full next
descriptor DMA address. The fourth link is zero.

`S31_RX_DMA_PREP` reports the verified base and list geometry with
`armed=0`. The allocation lives through the guarded analog observation
and is freed when the synchronous operation returns, including on an
analog failure. Any allocation or validation failure stops the profile
before the analog observation. No address is handed to the MAC.

## Evidence and deferred MAC snapshot

The prior physical run verified 12 PBUS commands including the inverse,
skipped noise setup, and kept the TX clocks disabled. AGC 0x50 and 0x6c
read `00010708` and `fe000000` before and during RX. LO lock and beacon
reception remain unestablished.

The descriptor and register contract comes from the local Orion ECO0
audit of ROM SHA-256
`a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87`,
SDK revision `08e0d30a`, and vendor oracle ELF SHA-256
`9c10101079f3a76e9c54fa50fd09ad796f37ab6e8a10ee0036c0e97a7c49c6a3`.
The SDK defines MAC base `0x20104000` and DMA bounds
`0x2f000000..0x2f080000` (exclusive upper bound).

| Address | Audited meaning |
| --- | --- |
| `0x2010407c` | Vendor RX buffer init clears low eight bits |
| `0x20104080` | RX enable bit 31, reload bit 0 |
| `0x20104084` | Full RX descriptor base |
| `0x20104088` | RX next descriptor |
| `0x2010408c` | RX last descriptor, low 20 bits combined with high 12 bits from `0x20104c70` |
| `0x20104c48` | Event status |
| `0x20104c4c` | Event clear |
| `0x20104c68` | Vendor init sets low 20 bits to all ones |
| `0x20104c6c` | Vendor init sets low 20 bits to four |
| `0x20104c70` | Vendor init sets high 12 bits to encode `0x2f000000` |

`S31_RX_MAC_SNAPSHOT deferred` reflects the current hardware guard.
The worker checks the MAC/BB configuration word at modem syscon
`+0x18` for zero and the RX analog phase only changes the FE clocks.
Safe MAC MMIO access under those conditions is unproven. Before
adding reads, establish the exact ECO0 Wi-Fi APB clock, reset and
power prerequisites for these registers and show that the guarded
analog window satisfies them with MAC/BB disabled. Confirm that each
selected register, especially event status, is safe to read without
side effects. Claim only the exact read windows. This overlay adds
no MMIO resources.

Any subsequent activation requires separate evidence for RX-only
clocking, hardware auto-ACK inhibition and safe finite DMA shutdown
with ownership returned before release. RX enable, reload, base,
ACK/TX policy and IRQ registers remain untouched here.

## First physical attempt and DT correction

The first attempt (runtime-worker-mac-rx-dma-46) reached RX bootstrap,
but refused before allocation with RX DMA trial requires direct allocation
from the global pool. The original full flash and runtime were restored.
The built kernel has CONFIG_ARCH_DMA_DEFAULT_COHERENT=y, no custom DMA ops,
and the original Wi-Fi node had no dma-noncoherent property. Linux OF DMA
configuration therefore defaulted it to coherent, bypassing the global
coherent SRAM pool. The corrected experimental overlay explicitly marks
the Wi-Fi node dma-noncoherent, as required for the SRAM DMA path. No kernel
changes or relaxed address checks are needed for this retry. Physical
validation of the corrected DT subsequently passed; see below.

## Corrected physical validation

Orion `~/source/build/s31-runtime-worker-mac-rx-dma-retry-20261202`.
Kernel SHA256 `29053f4d29077f4117bdd7cf9ffe6450d3109ab0b7725bb19fefd9e5ea6ca483`;
DTB `444286bcd5ad2fe6ad5963b082bb8d111afddf4accf5daedcba99366b02b0d96`;
full candidate `aca6f3721e22979f67b39f6b66dd9ed2cfb3e231a9a6e0ab254c85fde805b343`.
Only the DT dma-noncoherent property changed relative to the failed image.
The optimized and ASan/UBSan descriptor and worker models passed. Strict
checkpatch had zero errors, warnings and checks.

```text
S31_RX_DMA_PREP base=0x2f034000 descriptors=4 buffer_bytes=2216 tail=NULL armed=0
S31_RX_MAC_SNAPSHOT deferred: MAC/BB-disabled guard does not qualify MAC MMIO access
S31_RX_ANALOG_RESET_REQUIRED outcome=restored stage=final commands_verified=12 pbus_latch=5ffa0000 pbus_mode=3ff87fff pbus_status=00800a50 noise=skipped
S31_RX_DMA_PREP_PHYSICAL_PASS
RESTORE_FULL_16MIB_DIGEST_PASS
RESTORED_RUNTIME_PASS
UART_FREE
FINAL_STATUS=0
```

All prior physical pass markers present; no kernel error matches.
The allocation was constructed by the CPU in actual DMA-coherent SRAM,
not armed. No MAC access, DMA transfer, interrupt, PLL lock, or received
frame is established by this result. The four descriptors remain a
finite list ending in NULL. The original 16 MiB image was restored with
SHA256 552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494.

Evidence SHA256:

- session.log: `b011a62f9a22b34d5a7e8044a18ba94740fc34486d2732bacafa1393e5ff38aa`
- owner.log: `2559529aa44c81c11ef6c96b7d82eadfe0b772e5ba55ddcf5051c564ea2913af`
- terminal-dmesg.log: `4e4816e5d2703fe2ab9e8cc84861fdd41ec8153aa9b24e12095bfad4300b99e8`
- candidate.uart: `c09da2e6f817042314e26d41f887e0c50bc1799c611883176f50aa71a9a8a952`
- restored.log: `6ae027d7c88b19687f0a24e7440a457add9340cdd8747b170658fce7a99ee724`
- restore-verify.log: `6b7bf4f52b672b199f47a50cbacbf435fb3c7598d17b13385e8e3190eed84a06`

