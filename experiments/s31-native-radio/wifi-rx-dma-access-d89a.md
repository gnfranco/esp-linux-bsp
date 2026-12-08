# D89-A — S31 MAC RX DMA bus access source gate (2026-12-08 UTC)

**Result: SOURCE_GATE_NO_GO for an additional physical experiment.**
D88 diagnostic PASS; no native beacon. No new MMIO, hardware access,
permission change, bootloader change, or flash operation in D89-A.

## Question and evidence

D88 (Linux 14e3401056b7b9be0332a72f280b6a3699ce7dd5, BSP
51594ef5799935c01615936d730d3e0c435c6eee) found no persistent changes
at any of the three full-buffer samples, descriptor samples or
observed cursor/event counters. CPU access to the coherent SRAM pool
and qualified Ethernet/USB DMA do not independently establish Wi-Fi
MAC bus access. A DMA fault could be an informative positive witness,
not an explanation already proven by D88.

The official [ESP32-S31 TRM pre-release v0.2](https://documentation.espressif.com/esp32-s31_technical_reference_manual_en.pdf)
section 5.3.4 (PDF page 319), explicitly requires memory access
permission for DMA. The host DMA list does not establish a specific
Wi-Fi MAC master/path; the PMS chapter is incomplete. Do not equate
Wi-Fi MAC embedded RX DMA with general-purpose DMA or modem REGDMA.

The baseline pins OpenSBI
[0940d8a5834d02b93e2be0e60ef6505767862875](https://github.com/gnfranco/opensbi/commit/0940d8a5834d02b93e2be0e60ef6505767862875).
Its open source platform/generic/espressif/esp32s31/apm.c initializes
HP_MEM_APM as one of four APM controllers: eight regions, all-mode
RWX attributes 0x7777, region mask 0xff and path enable mask 0x3f
at +0xc4. The pinned SDK register header defines the HP SRAM filter
start/end high and low fields as HRO and mid bits [18:7] as writable.
The source writes full-range values but this does not change the
fixed aperture high bits. D70-B2 exact retained FIT source audit
corroborated broad APM setup in the original binary, not a match
to a particular local OpenSBI ELF or effective post-handoff
per-master access. Do not modify these grants.

## Candidate error witness (source-only, not an approved read)

Pinned IDF 08e0d30a74ad0bfd5a34933142b80f45619ee410,
components/soc/esp32s31/register/soc/hp_mem_apm_reg.h,
reg_base.h and hp_peri0_pms_reg.h:

- DR_REG_HP_MEM_APM_BASE = 0x20504800. FUNC_CTRL +0xc4 has six
  enable bits [5:0]. M0 through M5 status addresses:
  0x205048c8, 0x205048d8, 0x205048e8, 0x205048f8, 0x20504908,
  0x20504918. Status [1:0] RO, bit0 authority exception and
  bit1 space exception. Adjacent +4 clear is WT: do not touch.
- For each path INFO0 at status+8 is RO: region [7:0], mode
  [17:16], ID [22:18]. INFO1 at status+12 is RO fault address.
  RO and explicit WT clear are encouraging but do not alone
  prove retention, ordering, ownership, or a nondestructive
  read under the actual native/reference runtime.
- HP_PERI0_PMS_HP_MEM_APM_CTRL_REG 0x20505060 gates register
  read permission according to security mode: bit0 TEE R/W
  default 1, bits1..3 REE0..2 HRO default zero. No permission
  changes; no attempt to force access. CPU mode, clock/power,
  and established effective access must precede any observation.

No S31-specific source inspected establishes Wi-Fi MAC RX DMA's
path ID, route, safe access and exception retention together.
An exception targeting the owned descriptor/buffer extent, with
a separately verified Wi-Fi master and fresh onset during RX,
could discriminate a memory access failure. A zero status or
unattributed exception would be inconclusive. The already
existing broad OpenSBI setup weakens, but does not disprove,
the generic permission hypothesis.

## Scope, audit and next gate

Codex CLI source-only directed audit (180s budget, exit 124); no
final stdout, partial stderr verified by independent inspection of
the source, pinned headers, D70-B2 and baseline documentation.
Private audit stderr SHA256:
7d45f618c832e580d77d6b6280f87fbcaebdfba650b5c317e0064ec2d63b195d.
Do not publish the raw audit log. Neither worktree was modified by
the audit; D88 restoration and validation remain the last bench gate.

Next discriminant: qualify exact Wi-Fi DMA master/path and effective
access/clock/retention through S31-specific official source, or
identify a safe, causally justified PHY/BB lifecycle prerequisite
from the receiving reference. If that cannot be established do
not guess MMIO, induce faults, weaken permissions, or repeat the
same RF trial. No association, active scan, deliberate TX, or
upstream PR. No functional Wi-Fi PASS.
