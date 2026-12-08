"""Synthetic UART and packet vectors. No SDK, serial device, or network."""

import unittest

from validate_trace import CONFIG, decode, validate

MATCH = 0x40012340
DECOY = MATCH + 8
START = 0x2f002010


def packet(index, payload, width):
    return bytes([width + 3]) + index.to_bytes(2, "little") + payload.to_bytes(width, "little")


def sync(index, pc=MATCH):
    return packet(index, ((pc >> 1) << 7) | 3, 5)


def capture(data):
    def snapshot(kind, values):
        return f"D86B {kind}" + "".join(
            f" {key}={values.get(key, 0):08x}" for key in CONFIG
        ) + " guards=1"

    pre = dict(clk=3, local=1, fifo=1)
    armed = dict(pre, start=START, end=START + 256, cursor=START,
                 config=0x10, filter=3, primary=MATCH)
    return "\n".join((
        f"D86B PC match={MATCH:08x} decoy={DECOY:08x} core=0 tcm=1",
        snapshot("PRE", pre), snapshot("ARMED", armed),
        f"D86B STOP cursor={START + len(data):08x} fifo=00000001 raw=00000000 guards=1",
        snapshot("POST", pre), f"D86B DATA n={len(data)} hex={data.hex()}",
        "D86B END result=capture",
    ))


class CaptureTest(unittest.TestCase):
    def test_single_sync(self):
        self.assertEqual(validate(capture(sync(0)), MATCH, DECOY), MATCH)

    def test_support(self):
        data = packet(0, 0x41f, 2) + sync(1) + packet(2, 0x44f, 2)
        self.assertEqual(validate(capture(data), MATCH, DECOY), MATCH)

    def test_bad_packet(self):
        cases = {
            "header reserved bits": b"\x28" + sync(0)[1:],
            "truncation": sync(0)[:-1],
            "anchor at start": bytes(14) + sync(0),
            "index gap": sync(1),
            "decoy": sync(0, DECOY),
            "wrong PC": sync(0, MATCH + 4),
            "duplicate sync": sync(0) + sync(1),
            "lost support": sync(0) + packet(1, 0x48f, 2),
            "missing sync": packet(0, 0x41f, 2),
            "full": bytes(256),
            "overflow": bytes(257),
            "unsupported address packet": packet(0, 2 | (DECOY << 8), 5),
            "nonzero sync padding": packet(0, (1 << 38) | 3, 5),
            "trailing bytes": sync(0) + bytes(1),
        }
        for name, data in cases.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                decode(data, MATCH, DECOY)

    def test_bad_uart(self):
        good = capture(sync(0))
        cases = {
            "overflow": good.replace("raw=00000000 guards=1\nD86B POST",
                                     "raw=00000001 guards=1\nD86B POST"),
            "full": good.replace("raw=00000000 guards=1\nD86B POST",
                                 "raw=00000002 guards=1\nD86B POST"),
            "lost": good.replace("fifo=00000001 raw=00000000 guards=1\nD86B POST",
                                 "fifo=00000007 raw=00000000 guards=1\nD86B POST"),
            "unrestored": good.replace("POST clk=00000003", "POST clk=00000002"),
            "guard": good.replace("guards=1", "guards=0"),
            "symbols": good.replace(f"match={MATCH:08x}", f"match={MATCH + 4:08x}"),
            "length": good.replace(" n=8 ", " n=9 "),
            "duplicate": good + "\nD86B END result=capture",
            "missing": good.rsplit("\n", 1)[0],
            "abort": good + "\nD86B ABORT reason=ownership_unproven",
        }
        for name, log in cases.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate(log, MATCH, DECOY)
