# D83 — RX gain generator and writer contract (2026-12-08 UTC)

Native kernel 49a9d9cbd17852ac7d29ef232bf55ef32a74cacf,
BSP 4a4b20760302633f04ce62e7585c451fe3424830. D82-C real
receiving reference beacons with paired 75/71 indices,
generation-completion marker set. Native D78 fixed bootstrap
79/79 and no DMA/MPDU/BRX movement. D82 does not prove gain RAM
contents or causal reception. [D82-C](wifi-rx-gain-lifecycle-reference-d82.md).

## D83-A directed audit and recovered archive provenance

Codex CLI read-only rc=0, pinned D82 reference ELF SHA256
e0c28af7a4f3c3a441d3fd0f6e9bbe2e20ccfdfdfce09ffc1b9960a2cbc39a17,
audit SHA256 76f50f032293be8c606214581f22cf52422ce4ac1c34476146bfc04e116d9154.
Located existing archival ECO0 ROM ELF in Linvora local Orion
archive (no Orion host access, no download):
`~/deps/archives/esp32s31/orion-20261202/bancada-s31.tar.gz`
member `reference-sdk/esp32s31_rev0_rom.elf`; manifest
513396 bytes, SHA256
a52ad7513deb656a910a5740125f1cce2c7941f11ce57213b7b43aea93d5ab87
matches prior D42 provenance. Selectively extracted only that
member into private D83 working area. Independent ELF mapping
comparisons to D81/D82 physical captures:
2f823ef8 512 bytes, 2f82860e 510 bytes, 2f8278d8 512 bytes;
all equal. Archive generator itself not physically re-read;
dispatch 2f8014e0 -> 2f826814..2f82694c (312 bytes),
body hash 28dd3ee278be6a31114a01f3587d3ed3cbbc68074a6d8ee3cbb17a3960372095.
No raw ROM/disassembly published; avoid further redundant source
captures now archive revision correlation is established.

| Stage | Source-backed contract | Limitation |
|---|---|---|
| ROM phy_gen_rx_gain_table | 312-byte routine, diagnostics-off path uses caller arrays and encoding lookup; writes packed caller-RAM entries and returns terminal index or sentinel 85. Integer step and quotient/remainder by six. | Physical units, hardware transfer function, source of actual lookup and segment inputs unqualified. |
| D82 ELF phy_set_rx_gain_table | 40012d78 calls generator twice (40012edc/f16), bounded/capped return 79 stored +0x121/+0x120. RAM bit9 set after both writers return, +0xa4 bit7 may bypass DC measurement. | Marker may be retained, no fresh calibration or gain RAM readback. |
| D82 ELF phy_wr_rx_gain_mem_new | 400129ca writes slots starting 0/80; combines generated packed entries with per-RF-index DC pairs (+0x14e/+0x1b4), BB DC corrections (+0x16e/+0x1e0) and mode0 IQ field (+0xd4[12:0]); uses +2[7:6]. Underlying 2f8013b8 -> 2f8274f0 writes FE ports 20100848/4c/50, strobes 20100844. | Enters PBUS debug mode, RX power and RX/TX clock changes. No gain-memory-content guarantee, no native safe access/ownership contract. |

The SDK DC path depends on RFPLL/PBUS measurement and the IQ path
includes loopback, a TX tone and estimator read 2010046c; cannot
be copied as a native passive operation. The writer needs independently
justified S31 RF/segment/encoding input data and per-device calibrated
coefficients. No such documented independent provenance established.
Do not use a generated table with arbitrary coefficients, do not
copy indices or vendor tables. **NO-GO native gain writes**; no
new MMIO in D83. **GO host-only algorithm model with synthetic
inputs** to test digital sequencing without calibration.

## D83-B host-only model

Isolated Codex CLI workspace-write rc=0. Independent host Python
model with caller-injected synthetic RF codes, segment widths,
starts, seven-entry lookup and thresholds. No hardware, vendor
lookup or input values, calibration data or ROM invocation.
Mapping and explicit safe input domain documented in
[d83/README.md](d83/README.md). Generates at most 85 caller-RAM
entries; stop at index84 and sentinel85 are distinct. Refuses
invalid generated code or output capacity without partial result.

11 focused test groups pass, independently replayed on Linvora:
hand-derived one-factor width perturbation inserts synthetic
packed entry 0x1090, changes terminal index 4 -> 5; min/max,
all six-code quotient transitions, zero-width segment skipping,
threshold/sentinel last slot, invalid shape/domain/lookup/capacity.
Host model SHA256 bdae998b9c76d52fd5553534c24049e636b937cdf79fe3618ecaccc20a1fcd6a;
tests 678769efe002af052b5819732ae8413ecab336fbd8f87173c3d1fb4d0263a4fb.
Synthetic model does not establish real S31 input values,
native gain or RF transfer function; no driver patch or XIP build
because the Linux source is unchanged.

**Decision:** qualified algorithm-only model; native configuration
NO-GO until reference-independent input/coefficients and calibrated
writer lifecycle are established. Next investigate safe, source-backed
calibration-data provenance or a genuinely orthogonal RX/LO
discriminant, not another same-window zero observation. Do not copy
75/71, source data or execute speculative analog or AGC operations.
No further physical run here; D82 original flash/runtime restored,
UART free. No native beacon or RFPLL lock proof. No upstream PR.
