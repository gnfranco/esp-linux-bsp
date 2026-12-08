"""Synthetic UART and packet vectors. No SDK, serial device, or network."""

import unittest

from validate_trace import CONFIG, RESET, decode, validate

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

    pre = RESET
    armed = dict(pre, start=START, end=START + 192, cursor=START, trigger=0,
                 config=0x10, filter=3, primary=MATCH)
    return "\n".join((
        f"D86B PC match={MATCH:08x} decoy={DECOY:08x} core=0 tcm=1",
        "D86B CLOCK original=00000000 armed=00000003 restored=00000000 reset=1",
        snapshot("PRE", pre), snapshot("T1PRE", pre), snapshot("ARMED", armed),
        f"D86B STOP cursor={START + len(data):08x} fifo=00000001 raw=00000000 guards=1",
        snapshot("POST", pre), snapshot("T1POST", pre), f"D86B DATA n={len(data)} hex={data.hex()}",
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
            "unrestored clock": good.replace("restored=00000000", "restored=00000003"),
            "already enabled clock": good.replace("original=00000000", "original=00000003"),
            "clock arm error": good.replace("armed=00000003", "armed=00000001"),
            "warm reset": good.replace("reset=1", "reset=3"),
            "unrestored config": good.replace("D86B POST local=00000001", "D86B POST local=00000000"),
            "trace1 changed": good.replace("D86B T1POST local=00000001", "D86B T1POST local=00000000"),
            "trace1 not default": good.replace("D86B T1PRE local=00000001", "D86B T1PRE local=00000000"),
            "guard": good.replace("guards=1", "guards=0"),
            "symbols": good.replace(f"match={MATCH:08x}", f"match={MATCH + 4:08x}"),
            "length": good.replace(" n=8 ", " n=9 "),
            "past endpoint": capture(sync(0).ljust(192, b"\0")),
            "bad cursor": good.replace(f"STOP cursor={START + 8:08x}",
                                       f"STOP cursor={START + 7:08x}"),
            "duplicate": good + "\nD86B END result=capture",
            "missing": good.rsplit("\n", 1)[0],
            "abort": good + "\nD86B ABORT reason=ownership_unproven",
        }
        for name, log in cases.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate(log, MATCH, DECOY)
