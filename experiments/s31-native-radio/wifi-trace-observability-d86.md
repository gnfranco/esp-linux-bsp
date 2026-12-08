# D86-A — trace observability source contract (2026-12-08 UTC)

After [D85](wifi-mac-bb-enable-bit28-d85.md), distinguish a
peripheral bus data trace from an instruction-retirement witness.

Source: official [ESP32-S31 TRM pre-release v0.2](https://documentation.espressif.com/esp32-s31_technical_reference_manual_en.pdf)
(1332 pages; Chapter 1, printed pp38–66; Debug Assistant,
printed pp385–400), and pinned IDF SDK
08e0d30a74ad0bfd5a34933142b80f45619ee410. No other ESP
target's semantics substituted. Directed Codex broad audit
timed out (124); conclusions below independently checked
against the TRM and S31 headers. Focused implementation
returned 0 (preflight only).

| S31 mechanism | Evidence | Limitation |
|---|---|---|
| MEM_MONITOR0 / 1 (2d003000 / 2d004000) | Data bus write logging to HP SRAM, records PC/address/type for CPU, selectable data match | Permitted source address ranges HP SRAM/external RAM; not modem MMIO; no arbitrary written value in record |
| BUS_MONITOR (2d002000) | Peripheral region read/write watch and exception PC/SP | IRQ/latched context, not non-halting ordered address/value buffer; actual modem path unqualified |
| TRACE0 / 1 (2d000000 / 2d001000) | RISC-V instruction trace, independent hart encoders, PC filter, nonstall mode, nonloop SRAM capture, indexed packets | Retired instruction/flow, not actual bus transactions or values; no timestamps; packet loss must be rejected |
| Debug probe | Named HP/LP targets in S31 SDK debug_probe_targets.h | No named Wi-Fi/BB/RF target; no speculative mux selection |

The published S31 trace programming procedure specifies
TCM 2f000000..2f07ffff or PSRAM 50000000..53ffffff as
destination, software trigger on/off, optional nonloop mode,
stop and FIFO-empty qualification, explicit loss status,
and packet header/index/address syntax. The SDK includes
S31 register definitions and root clock gate controls
20587024 bits0/1. But SOC_RISCV_TRACE_SUPPORTED is absent
in S31 caps; esp_riscv_trace has a P4 LL only in this SDK.
No supported S31 driver/lease found. Do not import P4 LL.

A narrowly filtered PC witness could establish actual
execution of known ROM/ELF stores without reading modem
registers or modifying RF. This is not proof of a bus
transaction, actual store data, TX isolation, or D85 inverse.

## Preflight and host-only test

[Sources](d86/preflight/) include no-Wi-Fi abort-only app
and limited single-hit sync/support parser, independently
tested four groups of synthetic fixtures (malformed packet,
index, decoy, loss/overflow, guard, restoration and UART).
No physical capture, not a general E-Trace decoder.
No firmware built or flashed. Arbitrary live TRACE programming
NO-GO: shared clock ownership, local gate access and unknown
capture cursor restoration. Do not run abort-only app on
the board just to check a known lack of qualification.

The next feasibility gate is a dedicated isolated cold-boot
image, no Wi-Fi initialization, explicit power-on reset,
both encoders at documented idle/reset defaults, exclusive
bounded static TCM buffer, exact clock and cursor restoration.
No permission changes, hardware watchpoints, halting/stalling,
or modem reads/writes. This is under focused review.

Kernel D78-B 49a9d9cbd178 unchanged; D82 receiving ELF
e0c28af7a4f3c3a441d3fd0f6e9bbe2e20ccfdfdfce09ffc1b9960a2cbc39a17
preserved privately before any future reuse of SDK build.
Original flash/runtime still restored after D82; no beacon
under Linux native, no upstream PR.
