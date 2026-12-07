#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise strict D72 validation with synthetic worker records."""
import unittest

from test_validate_d71 import LIVE, STATIC, base, edge, fixture
from validate_d71 import validate as validate_d71
from validate_d72 import EDGE_TAG, PAIR_TAG, validate


def gate_pair(line, gate):
    head, raw = line.split("raw_le=")
    return head + "raw_le=" + "/".join(word[:8] + f"{gate:02x}" + word[10:]
                                        for word in raw.split("/"))


def gate_edge(phase, start, old, new):
    header, before, after = edge(phase, start, start + 100, start + 200, 1, 1)
    return [header.replace("D71", "D72").replace("2010f00c", "2010f018"),
            gate_pair(before, old).replace("D71", "D72"),
            gate_pair(after, new).replace("D71", "D72")]


def trace(pre=LIVE):
    rows = []
    for line in fixture(pre):
        if "phase=POST_WINDOW" in line:
            line = line.replace("210000", "210001")
        if line.startswith("S31_D71_EDGE") and "phase=SET " in line:
            rows.extend(gate_edge("SET", 2_100_000, 4, 5))
            rows.extend(gate_edge("RESTORE", 211_500_000, 5, 4))
        if "phase=POST" in line:
            if line.startswith("S31_D71_PAIR"):
                line = gate_pair(line, 5)
            if line.startswith("S31_RX_PHY_SNAPSHOT"):
                head, raw = line.split(" raw=")
                words = raw.split("/")
                words[10] = "00000005"
                line = head + " raw=" + "/".join(words)
        rows.append(line)
    return rows


class D72ValidatorTest(unittest.TestCase):
    def test_exact_profile(self):
        log = "\n".join(trace())
        self.assertEqual(validate(log, base), dict(PRE=LIVE, POST_RX=STATIC, POST_WINDOW=LIVE))
        with self.assertRaises(RuntimeError):
            validate_d71(log, base)
        with self.assertRaises(RuntimeError):
            validate("\n".join(fixture()), base)

    def test_requires_movement_in_pre(self):
        with self.assertRaisesRegex(RuntimeError, "movement within PRE"):
            validate("\n".join(trace(STATIC)), base)

    def test_malformed_identity_and_placement(self):
        rows = trace()
        for i, line in enumerate(rows):
            if line.startswith((EDGE_TAG, PAIR_TAG)):
                for alternate in ([], [line, line], [line.replace("generation=1", "generation=2")],
                                  [line.replace("attempt=1", "attempt=2")]):
                    with self.assertRaises(RuntimeError):
                        validate("\n".join(rows[:i] + alternate + rows[i + 1:]), base)

    def test_policy_and_chronology(self):
        rows = trace()
        for i, line in enumerate(rows):
            if not line.startswith(PAIR_TAG):
                continue
            head, raw = line.split("raw_le=")
            words = raw.split("/")[0]
            for j in range(0, len(words), 8):
                bad = words[:j] + f"{int(words[j:j + 2], 16) ^ 1:02x}" + words[j + 2:]
                for pair in (f"{bad}/{words}", f"{bad}/{bad}"):
                    with self.assertRaises(RuntimeError):
                        validate("\n".join(rows[:i] + [head + "raw_le=" + pair] + rows[i + 1:]), base)
        for old, new in (("begin=2100000", "begin=1999999"),
                         ("begin=211500000", "begin=210999999"),
                         ("store=211500100", "store=211500005"),
                         ("addr=2010f018", "addr=2010f01c"),
                         ("end=10000400", "end=10001500"),
                         ("begin=210001300", "begin=209999999"),
                         ("end=210001400", "end=211500100")):
            with self.assertRaises(RuntimeError):
                validate("\n".join(rows).replace(old, new, 1), base)


if __name__ == "__main__":
    unittest.main()
