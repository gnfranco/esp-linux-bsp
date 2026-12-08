"""Validate the proposed D86B UART capture format without accessing a target."""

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
    pattern = "D86B " + kind + "".join(f" {key}=({value})" for key, value in fields)
    match = re.fullmatch(pattern, line)
    if match is None:
        raise ValueError(f"invalid {kind} marker")
    return match.groups()


def decode(data, expected, decoy):
    """Decode only the documented single-hit sync/support subset."""
    if not 0 < len(data) < CAPACITY:
        raise ValueError("empty or full capture")
    if (expected == decoy or any(pc == 0 or pc & 1 or pc > 0xffffffff
                                for pc in (expected, decoy))):
        raise ValueError("invalid symbol PCs")

    offset = 0
    index = 0
    hit = False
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
            if pc == decoy:
                raise ValueError("decoy PC captured")
            if pc != expected:
                raise ValueError("unexpected sync PC")
            if hit:
                raise ValueError("duplicate expected sync")
            hit = True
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
                if not hit:
                    raise ValueError("disable support before expected sync")
                ended = True
        else:
            raise ValueError("unsupported packet format")
        index += 1
        offset += length

    if not hit:
        raise ValueError("missing expected sync")
    return expected


def validate(log, expected, decoy):
    lines = [line for line in log.splitlines() if line.startswith("D86B")]
    if any(line.startswith("D86B ABORT") for line in lines):
        raise ValueError("target reported abort")
    if len(lines) != 10:
        raise ValueError("expected exactly ten D86B markers")
    match, other = record(lines[0], "PC", (
        ("match", HEX32), ("decoy", HEX32), ("core", "0"), ("tcm", "1")
    ))[:2]
    if (int(match, 16), int(other, 16)) != (expected, decoy):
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
                     trigger=0, config=0x10, filter=3, primary=expected):
        raise ValueError("incorrect armed configuration")

    cursor, fifo, raw, _ = record(lines[5], "STOP", (
        ("cursor", HEX32), ("fifo", HEX32), ("raw", HEX32), ("guards", "1")
    ))
    if int(fifo, 16) != 1 or int(raw, 16):
        raise ValueError("stop incomplete or full/overflow/loss status")
    count, data = record(lines[8], "DATA", (
        ("n", r"[1-9][0-9]{0,2}"), ("hex", r"(?:[0-9a-f]{2}){1,191}")
    ))
    data = bytes.fromhex(data)
    if int(count) != len(data) or int(cursor, 16) - start != len(data):
        raise ValueError("capture lengths disagree")
    record(lines[9], "END", (("result", "capture"),))
    return decode(data, expected, decoy)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--match", required=True, type=lambda s: int(s, 16))
    parser.add_argument("--decoy", required=True, type=lambda s: int(s, 16))
    args = parser.parse_args()
    try:
        pc = validate(args.log.read_text(encoding="ascii"), args.match, args.decoy)
    except (OSError, ValueError) as error:
        print(f"D86B FAIL {error}", file=sys.stderr)
        return 1
    print(f"D86B PASS sync={pc:08x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
