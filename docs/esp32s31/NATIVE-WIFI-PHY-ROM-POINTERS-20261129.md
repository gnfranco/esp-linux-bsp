# S31 PHY ROM getter and private parameter-pointer experiment (2026-11-29 UTC)

Continuation of NATIVE-WIFI-ROM-U-MODE-20261129.md. Kernel
experiment/s31-native-wifi-irq-broker remains 24df98b8959a.
No flash, OpenSBI, kernel or DT changes.

## Source and silicon contract

Pinned PHY closure from codex-phy-entry-02/audit-final.log,
libphy.a SHA256 116c7c3a55e2ddfd7937edad2667b5d64717f1967519a0201ca6354246f0b1a2.
ELF symbol phy_param has size 492, .data.phy_param alignment 4.
phy_get_romfunc_addr loads its local parameter address and calls
phy_param_addr, then phy_get_romfuncs; stores returned table
pointer and replaces **11** callback slots, not ten:
offsets 0/4 (I2C enter/exit critical), 8/12 (I2C mask/hostid),
20 (RX comp), 24/28/32 (temperature sensor power/range/value),
36/40 (Wi-Fi/BT TX table), 48 (TX gain compensation).
Offsets 16 and 44 are not replaced by this initializer.
Private initializer.dis and callback-offsets.tsv SHA256
47d347e5ad020308e17757b50af43bd321b84e20949bf2fb7290c0015c485714.
Actual callback semantics and complete table size remain unproven.

Read-only hardware probe samples both entry points and 32
words each from the function region and observed table region.
Chip word 0x20, ECO0; entry 0x2f8011f8 jumps to 0x2f824a8c,
0x2f8011fc jumps to 0x2f824a82. Independent disassembly:
getter loads word at absolute 0x2f07fc3c into a0, returns;
setter stores a0 at absolute 0x2f07fc40, returns. Both are
ten-byte leaf functions. No other effects in inspected bodies.
Private getter-body.bin SHA256
c43e9b790c564a0d21572661c1fabfcc0572779f1a5ac9bc1c63bd366f22cf26;
setter-body.bin SHA256
9fc2bf3dfa700ebd4a6b5110d6778422fe6cfb0b0fcf1ca2d80b8751e2ca1d14.
Physical slots initially table=0x2f07f944, param=0.
First 13 table words are aligned instruction addresses within
masked ROM; following words are not all function pointers.
Do not infer the size or ownership of the table from capture.

## Hardware execution

RV32IMAC ilp32 static binaries from toolchain 14.1.1, strict
warnings. Trusted root lab only, existing /dev/mem O_RDONLY.
Two exact ROM RX pages at their original relative displacement,
fingerprints checked immediately before invocation. State page
mapped at exact absolute address with MAP_FIXED_NOREPLACE;
reject any unexpected returned VA. Physical state is mapped RO
only. Getter called four times per hart, returning 0x2f07f944.
Unmap physical page; map anonymous private RW page at same VA.
Getter reads synthetic slot value, setter stores pointer to
aligned 492-byte local buffer then clears it. Adjacent words
unchanged. No real SRAM setter call. Unmap private page and
remap physical RO; verify both original slots and getter again.
Both harts passed independently; 8 primary physical getter
calls, 2 additional physical getter rechecks, 2 private getter
calls and 4 private setter calls. Each child pinned to hart,
bounded by alarm; no promise of recovery from hardware hang.
No actual vendor initializer, callback installation or RF call.
A shadow page establishes CPU virtual-address semantics only:
DMA, ROM cross-hart/ISR sharing, physical aliases, and other
absolute references may require real shared SRAM. Do not equate
it with validated PHY data placement or hardware ownership.

Both sessions rc0, read marker S31_ROM_USER_READ_COMPLETE,
execution marker S31_PHY_ROM_GETTER_SHADOW_PASS. Same boot ID
within each session, both harts online and eth0 present before
and after, no screened kernel fault, UART free. Original Linux
remains installed; temporary RAM uploads removed, no flash write.

## Reproducibility

Private rom-phy-getters-01:
read-rv32 38064 bytes SHA256
f0a3f451ca779c12e19ea8db10bf9a7a2b40b2c8424678f3273d14c1f04f183d;
read-rv32.gz 25644 bytes SHA256
64d055c3629f2f97bf904bcde246858aead5c1d684fbda39ec4152e2920b38cc;
exec-rv32 42168 bytes SHA256
2d65ee81e8e6435a29ebab3213c69efb2b0531aea411544c2b9f79f786eb07e6;
exec-rv32.gz 26935 bytes SHA256
687269ac875256eb54e5a637dda7dffd7dea494daa85650129b143b5874fbc31.
Evidence archive 9955 bytes SHA256
490ea7e7e4ce8c14a07e62b7ee5e9c3147b3014ab6d3821d9d5b087a059da520,
replicated and manifest-verified in private rom-phy-getters-01.
Raw UART on Orion:
s31-rom-phy-getters-20261129/candidate.uart SHA256
a80980d498644d201edbb8717e04cdbc1140ba879ca5a49c1433f644ba4a5e9a;
s31-rom-phy-shadow-20261129/candidate.uart SHA256
dfbc4c76dbcffe6e33c6b82ad663b7cc643163fac8c5565dc9b4123e09d5a213.
Probe source published, no vendor binary or raw capture committed,
no upstream PR.

## Next gate

Qualify an offline/isolated execution of the actual
phy_get_romfunc_addr initializer with its real 492-byte parameter
object and eleven callback addresses, on a private page seeded
from observed table state. Verify exact modifications and
untouched words. Before invoking callbacks, establish their ABI,
actual critical synchronization and all physical resource
ownership; no empty successful callbacks. Resolve whether
shadowed storage is valid for other vendor/ROM references and
hardware DMA before full calibration. F-only DT and ilp32f
runtime remain required for vendor library execution.
