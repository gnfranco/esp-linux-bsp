#!/usr/bin/env python3
"""Inspect the first contiguous sync after a TRM §1.5.5 anchor boundary."""

import sys

from validate_trace import (
    END_OFFSET,
    capture_arguments,
    capture_bytes,
    check_symbols,
)


def inspect(data, on, off, begin, end, first, last):
    """Return whether the range start is supported, plus partial diagnostics."""
    check_symbols(on, off, begin, end, first, last)
    if not 0 < len(data) < END_OFFSET:
        raise ValueError("empty or full capture")

    offset = len(data) - len(data.lstrip(b"\x00"))
    if not 14 <= offset < len(data):
        return False, ["NO_INITIAL_ANCHOR_BOUNDARY"]

    lines = [f"ANCHOR_BOUNDARY prefix={offset}"]
    index = 0
    while offset < len(data):
        length = data[offset]
        if not 4 <= length <= 13 or offset + length > len(data):
            return False, lines + [f"UNDECODED_FRAMING offset={offset}"]
        got = int.from_bytes(data[offset + 1:offset + 3], "little")
        if got != index:
            return False, lines + [f"UNDECODED_INDEX offset={offset} index={got} expected={index}"]

        payload = int.from_bytes(data[offset + 3:offset + length], "little")
        if length == 8 and payload & 0xf == 3 and not payload >> 38:
            pc = ((payload >> 7) & 0x7fffffff) << 1
            lines.append(f"SYNC offset={offset} index={index} pc={pc:08x}")
            if not first <= pc <= last or pc & 3:
                return False, lines + ["SYNC_OUTSIDE_LINKED_RANGE"]
            lines.append(f"SUPPORTED_IN_RANGE_PC pc={pc:08x}")
            trailing = len(data) - offset - length
            if trailing:
                lines.append(f"UNINSPECTED_SUFFIX n={trailing}")
            return pc == first, lines

        # Accept the neutral index-zero support observed in D86C, or an
        # index-zero enable with the same nochange/full-address options.
        if length == 5 and payload & ~0x04df == 0 and payload & 0x040f == 0x040f:
            if (payload >> 6) & 3 == 2:
                return False, lines + [f"TRACE_LOSS offset={offset}"]
            if index != 0 or payload not in (0x040f, 0x041f):
                return False, lines + [f"UNEXPECTED_SUPPORT offset={offset}"]
            lines.append(f"SUPPORT offset={offset} index=0 enable={(payload >> 4) & 1} qual=0 full=1")
        else:
            return False, lines + [f"UNDECODED_PACKET offset={offset} index={index}"
                                   f" length={length} format={payload & 3}"]
        offset += length
        index += 1
    return False, lines + ["MISSING_SYNC"]


def main():
    log, symbols = capture_arguments(__doc__)
    try:
        data = capture_bytes(log.read_text(encoding="ascii"), *symbols)
        qualified, lines = inspect(data, *symbols)
    except (OSError, ValueError) as error:
        print(f"D86D INVALID_CAPTURE {error}", file=sys.stderr)
        return 1
    for line in lines:
        print(line)
    result = "RANGE_START_SUPPORTED" if qualified else "RANGE_SELECTION_INCONCLUSIVE"
    print(f"D86D PARTIAL {result}")
    return 0 if qualified else 2


if __name__ == "__main__":
    sys.exit(main())
