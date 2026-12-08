"""Synthetic UART and packet fixtures. No target access."""

import unittest

from validate_trace import CONFIG, END_OFFSET, RESET, decode, validate

ON = 0x40001000
BEGIN = ON + 4
END = BEGIN + 20
OFF = END
FIRST = BEGIN + 8
LAST = END - 4
SYMBOLS = (ON, OFF, BEGIN, END, FIRST, LAST)
START = 0x2f001010


def packet(index, payload, width):
    return bytes([3 + width]) + index.to_bytes(2, "little") + payload.to_bytes(width, "little")


def sync(index=0, pc=FIRST, extra=0):
    return packet(index, 3 | (pc >> 1) << 7 | extra, 5)


def support(index, options=0x40f):
    return packet(index, options, 2)


def capture(data):
    def marker(kind, state):
        words = " ".join(f"{key}={state[key]:08x}" for key in CONFIG)
        return f"D86D {kind} {words} guards=1"

    armed = dict(RESET, start=START, end=START + END_OFFSET, cursor=START,
                 trigger=0, config=0x10, filter=3, compare=0x00010c14,
                 primary=FIRST, secondary=LAST)
    return "\n".join((
        f"D86D PC on={ON:08x} off={OFF:08x} begin={BEGIN:08x} end={END:08x}"
        f" first={FIRST:08x} last={LAST:08x} core=0 tcm=1",
        "D86D CLOCK original=00000000 armed=00000003 restored=00000000 reset=1",
        marker("PRE", RESET),
        marker("T1PRE", RESET),
        marker("ARMED", armed),
        marker("STOP", dict(armed, cursor=START + len(data))),
        marker("POST", RESET),
        marker("T1POST", RESET),
        f"D86D DATA n={len(data)} hex={data.hex()}",
        "D86D END result=capture",
    ))


class TraceTests(unittest.TestCase):
    def test_positive(self):
        self.assertEqual(validate(capture(sync()), *SYMBOLS), FIRST)
        stream = support(0, 0x41f) + sync(1) + support(2, 0x44f)
        self.assertEqual(validate(capture(stream), *SYMBOLS), FIRST)

    def test_reject_bad_streams(self):
        for case, stream in {
            "empty": b"",
            "support only": support(0),
            "B-shaped partial evidence": bytes(14) + support(0) + bytes(13),
            "initial anchor then sync": bytes(14) + sync(),
            "zero tail": sync() + bytes(13),
            "unframed sync": b"junk" + sync(),
            "truncation": sync()[:-1],
            "reserved header": bytes([0x28]) + sync()[1:],
            "stale starting index": sync(17),
            "index gap": sync() + support(2),
            "sync padding": sync(extra=1 << 38),
            "start store": sync(pc=ON),
            "stop store": sync(pc=OFF),
            "unfiltered first PC": sync(pc=BEGIN),
            "first excluded NOP": sync(pc=BEGIN + 4),
            "later allowed NOP": sync(pc=LAST),
            "anchored format2 and terminal support": (
                bytes(14) + support(0) + sync(1) + packet(2, 2, 5) + support(3, 0x45f)
            ),
            "interior halfword": sync(pc=BEGIN + 2),
            "unknown PC": sync(pc=0x40005000),
            "valid and unknown PC": sync() + sync(1, pc=0x40005000),
            "duplicate sync": sync() + sync(1),
            "encoder loss": sync() + support(1, 0x48f),
            "missing full-address option": support(0, 0x01f) + sync(1),
            "unknown format": sync() + packet(1, 2, 1),
            "data after disable": sync() + support(1) + sync(2),
            "full": sync() + bytes(END_OFFSET - len(sync())),
        }.items():
            with self.subTest(case=case), self.assertRaises(ValueError):
                decode(stream, *SYMBOLS)

    def test_reject_bad_markers(self):
        original = capture(sync())
        for case, modified in {
            "abort": original + "\nD86D ABORT reason=drain_or_trace1",
            "duplicate/stale capture": original + "\n" + original,
            "B markers": original.replace("D86D", "D86B"),
            "wrong boot": original.replace("reset=1", "reset=3"),
            "wrong clock restore": original.replace("restored=00000000", "restored=00000003"),
            "broken canary": original.replace("guards=1", "guards=0"),
            "filter off": original.replace("config=00000010 filter=00000003",
                                           "config=00000010 filter=00000002"),
            "wrong comparator mode or flags": original.replace("compare=00010c14", "compare=00000c14"),
            "wrong primary": original.replace(f"primary={FIRST:08x}", f"primary={FIRST >> 1:08x}"),
            "wrong secondary": original.replace(f"secondary={LAST:08x}", f"secondary={OFF:08x}"),
            "wrong UART range": original.replace(f"first={FIRST:08x}", f"first={BEGIN:08x}"),
            "bad restore": original.replace("POST local=00000001", "POST local=00000000"),
            "count mismatch": original.replace("DATA n=8", "DATA n=9"),
            "cursor stale": original.replace(f"cursor={START + 8:08x}", f"cursor={START:08x}"),
            "cursor full": original.replace(f"cursor={START + 8:08x}",
                                            f"cursor={START + END_OFFSET:08x}"),
            "raw full": original.replace("raw=00000000", "raw=00000002"),
            "raw overflow": original.replace("raw=00000000", "raw=00000001"),
            "lost state": original.replace("fifo=00000001", "fifo=00000007"),
        }.items():
            with self.subTest(case=case), self.assertRaises(ValueError):
                validate(modified, *SYMBOLS)

    def test_reject_stale_symbols(self):
        with self.assertRaisesRegex(ValueError, "differ from linked symbols"):
            validate(capture(sync()), *(pc + 0x100 for pc in SYMBOLS))
        with self.assertRaisesRegex(ValueError, "invalid linked probe layout"):
            validate(capture(sync()), ON, OFF, BEGIN + 4, END, FIRST, LAST)
        with self.assertRaisesRegex(ValueError, "invalid linked probe layout"):
            validate(capture(sync()), ON, OFF, BEGIN, END, BEGIN, LAST)


if __name__ == "__main__":
    unittest.main()
