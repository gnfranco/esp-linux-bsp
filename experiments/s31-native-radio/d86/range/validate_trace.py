"""Validate the proposed D86D UART capture format without accessing a target."""

import argparse
import re
import sys
from pathlib import Path

CAPACITY = 256
HEX32 = r"[0-9a-f]{8}"
END_OFFSET = 192
CONFIG = (
    "local", "start", "end", "cursor", "trigger", "config", "filter",
    "match_control", "compare", "primary", "secondary", "resync", "ahb",
    "intr", "fifo", "raw", "date",
)
RESET = dict.fromkeys(CONFIG, 0)
RESET.update(local=1, end=0xffffffff, trigger=0xc, resync=0x80,
             fifo=1, date=36733584)


def record(line, kind, fields):
    pattern = "D86D " + kind + "".join(f" {key}=({value})" for key, value in fields)
    match = re.fullmatch(pattern, line)
    if match is None:
        raise ValueError(f"invalid {kind} marker")
    return match.groups()


def check_symbols(on, off, begin, end, first, last):
    if (any(not 0 < pc <= 0xffffffff or pc & 3 for pc in (on, off, begin, end, first, last))
            or begin != on + 4 or end != begin + 20 or off != end
            or first != begin + 8 or last != end - 4):
        raise ValueError("invalid linked probe layout")


def decode(data, on, off, begin, end, first, last):
    """Decode the short, linear probe's documented sync/support subset."""
    check_symbols(on, off, begin, end, first, last)
    if not 0 < len(data) < END_OFFSET:
        raise ValueError("empty or full capture")

    offset = 0
    index = 0
    hit = None
    ended = False
    while offset < len(data):
        if ended:
            raise ValueError("packet after terminal support")
        length = data[offset]
        if not 4 <= length <= 13 or offset + length > len(data):
            raise ValueError("invalid packet length or anchor")
        if int.from_bytes(data[offset + 1:offset + 3], "little") != index:
            raise ValueError("packet index discontinuity")
        payload = int.from_bytes(data[offset + 3:offset + length], "little")
        if length == 8 and payload & 0xf == 3:
            if payload >> 38:
                raise ValueError("nonzero sync padding")
            pc = ((payload >> 7) & 0x7fffffff) << 1
            if not first <= pc <= last or pc & 3:
                raise ValueError("sync PC outside linked comparator range")
            if hit is not None:
                raise ValueError("multiple sync packets in linear probe")
            hit = pc
        elif length == 5 and payload & 0xf == 0xf:
            if payload & ~0x04df or not payload & 0x0400:
                raise ValueError("unsupported encoder options")
            qualifier = (payload >> 6) & 3
            if qualifier == 2:
                raise ValueError("encoder reported trace loss")
            if payload & 0x10:
                if index or qualifier:
                    raise ValueError("unexpected enable support")
            else:
                if hit is None:
                    raise ValueError("disable support before expected sync")
                ended = True
        else:
            raise ValueError("unsupported packet format")
        index += 1
        offset += length

    if hit is None:
        raise ValueError("missing expected sync")
    if hit != first:
        raise ValueError("sync did not start at the first allowed NOP")
    return hit


def capture_bytes(log, on, off, begin, end, first, last):
    check_symbols(on, off, begin, end, first, last)
    lines = [line for line in log.splitlines() if line.startswith("D86D")]
    if any(line.startswith("D86D ABORT") for line in lines):
        raise ValueError("target reported abort")
    if len(lines) != 10:
        raise ValueError("expected exactly ten D86D markers")
    pcs = record(lines[0], "PC", (
        ("on", HEX32), ("off", HEX32), ("begin", HEX32), ("end", HEX32),
        ("first", HEX32), ("last", HEX32), ("core", "0"), ("tcm", "1"),
    ))[:6]
    if tuple(int(pc, 16) for pc in pcs) != (on, off, begin, end, first, last):
        raise ValueError("UART PCs differ from linked symbols")
    record(lines[1], "CLOCK", (
        ("original", "00000000"), ("armed", "00000003"),
        ("restored", "00000000"), ("reset", "1"),
    ))

    fields = tuple((key, HEX32) for key in CONFIG) + (("guards", "1"),)
    for position, kind in ((2, "PRE"), (3, "T1PRE"), (6, "POST"), (7, "T1POST")):
        words = record(lines[position], kind, fields)[:-1]
        if dict(zip(CONFIG, (int(word, 16) for word in words))) != RESET:
            raise ValueError(f"{kind} differs from S31 reset state")
    words = record(lines[4], "ARMED", fields)[:-1]
    armed = dict(zip(CONFIG, (int(word, 16) for word in words)))
    start = armed["start"]
    if start & 15 or not 0x2f000010 <= start <= 0x2f080000 - CAPACITY - 16:
        raise ValueError("invalid capture bounds")
    if armed != dict(RESET, start=start, end=start + END_OFFSET, cursor=start,
                     trigger=0, config=0x10, filter=0x03, compare=0x00010c14,
                     primary=first, secondary=last):
        raise ValueError("incorrect armed configuration")

    words = record(lines[5], "STOP", fields)[:-1]
    stopped = dict(zip(CONFIG, (int(word, 16) for word in words)))
    cursor = stopped["cursor"]
    if stopped != dict(armed, cursor=cursor) or not start < cursor < armed["end"]:
        raise ValueError("stop state differs from armed state or cursor is out of bounds")
    count, data = record(lines[8], "DATA", (
        ("n", r"[1-9][0-9]{0,2}"), ("hex", r"(?:[0-9a-f]{2}){1,191}")
    ))
    data = bytes.fromhex(data)
    if int(count) != len(data) or cursor - start != len(data):
        raise ValueError("capture lengths disagree")
    record(lines[9], "END", (("result", "capture"),))
    return data


def validate(log, on, off, begin, end, first, last):
    data = capture_bytes(log, on, off, begin, end, first, last)
    return decode(data, on, off, begin, end, first, last)


def capture_arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("log", type=Path)
    for symbol in ("on", "off", "begin", "end", "first", "last"):
        parser.add_argument(f"--{symbol}", required=True, type=lambda s: int(s, 16))
    args = parser.parse_args()
    return args.log, (args.on, args.off, args.begin, args.end, args.first, args.last)


def main():
    log, symbols = capture_arguments(__doc__)
    try:
        pc = validate(log.read_text(encoding="ascii"), *symbols)
    except (OSError, ValueError) as error:
        print(f"D86D FAIL {error}", file=sys.stderr)
        return 1
    print(f"D86D PASS sync={pc:08x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
