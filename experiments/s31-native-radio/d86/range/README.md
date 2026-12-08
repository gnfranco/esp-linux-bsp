# D86-D cold TRACE0 range-filter detector

D86-C's cold unfiltered capture established the first sync at the linked
`window_begin` fence (`0x4000a1e4` in the previous ELF) through the TRM §1.5.5
anchor boundary and a format-3/subformat-0 packet. D86-B's equality capture
yielded support evidence only. D86-D moves the expected first sync to the
third instruction in the five-instruction window. See the [D86-C report](../../wifi-trace-unfiltered-d86c.md)
and [S31 TRM v0.2](https://documentation.espressif.com/esp32-s31_technical_reference_manual_en.pdf).

The probe keeps the direct ON store, fence, four 32-bit NOPs, OFF store, fence
and return. The primary comparator takes the linked byte PC
`d86d_range_first = d86d_window_begin + 8` with predicate `>=`. The secondary
takes `d86d_range_last = d86d_window_end - 4` with predicate `<=`. The inclusive
range covers the final three NOPs. The ON and OFF stores, fence and first NOP
are excluded. Both inputs are `iaddr`, mode is `P && S`, and notifications are
disabled. The pinned S31 header at ESP-IDF commit
`08e0d30a74ad0bfd5a34933142b80f45619ee410` gives comparator control
`0x00010c14` and enabled filter control `0x00000003`.

The detector retains D86-C's exclusive TRACE ownership contract, CPU0
power-on and one-shot guards, PMS checks, root gate sequence, and read-only
TRACE1 snapshots. It uses full addressing, nonstall and nonloop operation,
a guarded static TCM destination and bounded drain. It programs the
comparators with the filter disabled, sets MATCH_COMP, then sets FILTER_EN.
After a clean drain and stable snapshot it disables the filter first,
restores the changed registers and cursor, checks exact TRACE0 and TRACE1
readbacks, and restores and reads back the root gates. The dedicated image
requires no debugger or other trace client. CPU interrupts remain enabled
as in D86-C.

## Host commands

Supply all six addresses independently from the D86-D image's linked symbols.
The options correspond to `d86d_on_pc`, `d86d_off_pc`, `d86d_window_begin`,
`d86d_window_end`, `d86d_range_first` and `d86d_range_last`, in that order.
Both tools require the complete D86D UART marker sequence with exact snapshot,
guard, comparator, cursor and restore values.

```sh
python3 range/validate_trace.py capture.uart --on "$ON" --off "$OFF" --begin "$BEGIN" --end "$END" --first "$FIRST" --last "$LAST"
python3 range/inspect_anchor.py capture.uart --on "$ON" --off "$OFF" --begin "$BEGIN" --end "$END" --first "$FIRST" --last "$LAST"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s range -v
```

The strict validator walks from byte zero and requires the complete stream
to fit its documented sync/support subset and start synchronization at the
first allowed NOP. Unknown framing, including an initial zero run, fails
strict validation.

The partial inspector uses only the first nonzero byte after an initial run
of at least 14 zero bytes to establish a boundary. It follows exact packet
lengths and consecutive indexes from zero. It accepts a direct sync or one
initial full-address, no-change support packet, including the neutral support
observed in D86-C. Unknown or malformed preceding packets, loss, and an
earlier excluded sync stop inspection. A sync at a later allowed NOP supports
that in-range PC while leaving range selection inconclusive. Only a sync at
the first allowed linked NOP yields `PARTIAL RANGE_START_SUPPORTED`. The
inspector returns 0 for that partial result, 2 for inconclusive packet evidence
and 1 for invalid capture metadata or input errors. Whole-capture acceptance
comes only from the strict validator.

Bytes after the inspected sync remain opaque. They may include format-2
address-only records or terminal support, as in the D86-C replay. Format-2
address/status fields and terminal ordering remain unresolved for that replay.
The inspector reports the suffix length without classifying any bytes as
padding. The initial zero run establishes a boundary without establishing
the anchor cadence or the completeness of the stream.

This implementation has synthetic host test coverage. Firmware compilation, link verification and target operation completed subsequently; see [D86-D physical report](../../wifi-trace-range-d86d.md).
