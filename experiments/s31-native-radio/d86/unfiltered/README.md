# D86-C cold TRACE0 transport discriminator

`reference.c` is a standalone replacement `app_main` for the pinned D68 ESP32-S31 project at ESP-IDF commit `08e0d30a74ad0bfd5a34933142b80f45619ee410`. Its ownership contract is a dedicated image with no other trace clients and no debugger attached. The compile-time configuration checks and runtime reset snapshots supplement that contract. Before any separately authorized hardware use, verify the linked image for exclusive TRACE ownership, static TCM placement, and the probe's instructions and symbols.

The source retains the CPU0 POWERON and one-shot guards, trusted PMS checks, root gate sequence `0 → 3 → 0`, and exact TRACE0/TRACE1 reset snapshots. TRACE1 is read-only. The pinned S31 `trace_reg.h` defines `FILTER_EN=0` as always match. The source leaves all filter and comparator registers at their verified reset values. It programs full addressing and clears loop, restart and stall. Trace interrupts and resync remain disabled. The source contains no local reset, force, modem, Wi-Fi, or RF operations.

The probe writes ON directly to TRACE0 TRIGGER, executes an I/O fence and four 32-bit no-ops, then writes OFF to the same register. Both writes keep loop and restart clear, including the stop write. The normal instruction path between the two stores is straight-line and contains no calls or loops. The ON store is at `d86c_on_pc` (the function entry). The accepted PC window is the five instruction starts in `[d86c_window_begin, d86c_window_end)`. The exclusive end is also `d86c_off_pc`, the OFF store.

CPU interrupts remain enabled. An interrupt or scheduler switch may introduce other PCs or delay execution of OFF, so the five-instruction window describes the normal source path and provides no wall-clock bound. Normal preemption is contained by the nonstall, nonloop, no-restart configuration and the guarded static destination. Trace writes stop at the programmed endpoint even if execution of OFF is delayed. Unexpected or unsupported packets, full, overflow and lost status fail closed. A valid in-window sync establishes transport of that PC only. The output cannot establish that preemption never occurred.

The 256-byte static arena has guard words on both sides, a verified TCM address, and an endpoint at START + 192. The source checks the untouched fill beyond the cursor. The post-stop drain is bounded by the inherited 4,096 polls and requires empty/idle with raw status zero. On uncertain teardown the static destination remains reserved and the source leaves the gates enabled. After a clean drain and stable snapshot, the source restores the modified registers and saved cursor, verifies both cores, then restores and verifies the root gate value.

## Host contract

Supply addresses from the separately verified candidate ELF, independently of UART. The options map to `d86c_on_pc`, `d86c_off_pc`, `d86c_window_begin`, and `d86c_window_end`, respectively.

```sh
python3 unfiltered/validate_trace.py capture.uart --on "$ON" --off "$OFF" --begin "$BEGIN" --end "$END"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s unfiltered -v
```

The validator requires one complete D86C marker sequence, exact armed and restored snapshots, a clean stop, and matching byte count and cursor delta. It rejects duplicate captures, mismatched linked symbols, and nonzero initial or discontinuous packet indexes. Capture provenance still requires the UART log from the intended cold boot. A byte-for-byte replay with the same linked addresses cannot be distinguished by this format.

The decoder walks the cursor-delimited bytes from offset zero. It requires S31 TRM §1.6 framing as recorded in the [S31 TRM v0.2](https://documentation.espressif.com/esp32-s31_technical_reference_manual_en.pdf), including the length and reserved bits, contiguous little-endian indexes, and LSB-first payload. Zero-based index origin is a conservative host constraint inherited from the earlier fixture contract. It requires exactly one format-3/subformat-0 sync with a full-address PC on an instruction boundary inside the window. It accepts optional format-3/subformat-3 support in order with the full-address option and rejects trace loss. Any other packet type makes the result inconclusive.

S31 TRM §1.6 describes a 14-zero-byte anchor every 128 transmitted packets. Even at four bytes per packet, that cadence is outside this capture's capacity. The host rejects anchors and all other zero runs at frame boundaries. The reviewed notes establish neither an initial anchor nor trailing zero fill for this capture mode. The D86-B 32-byte span is partial evidence of transport writes, with a support-shaped record and no validated PC. Its framing and PC generation remain unresolved. [D86-B report](../../wifi-trace-cold-qualification-d86.md)

Physical outcome: [D86-C report](../../wifi-trace-unfiltered-d86c.md) (exact unfiltered PC, strict whole stream FAIL). The separate inspect_anchor.py inspects only a documented anchor boundary after all hardware markers validate; no whole-stream PASS.
