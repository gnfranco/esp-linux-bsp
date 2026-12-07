#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise strict D71 validation with synthetic worker records."""
import unittest

from test_validate_d68 import base
from test_validate_d70b2 import trace, vector
from validate_d70b2 import validate as validate_legacy
from validate_d71 import EDGE_TAG, PAIR_TAG, RESULT_TAG, validate

STATIC = (262,) * 5
LIVE = (262, 263, 262, 263, 262)
MAP = 0x66660000


def pair(phase, side, begin, end, route):
    ctrl = 0x8005b000 if phase.startswith("POST") else 0x0005b000
    fe = 0x4080ca50 if phase == "PRE" else 0x4080c850
    raw = vector((route, 4, 4, MAP, ctrl, 0x04000000, 0, 0x40000000, fe), 2)
    return (f"{PAIR_TAG}v=1 generation=1 attempt=1 phase={phase} side={side}"
            f" begin={begin} end={end} reads=2 valid=1 raw_le={raw}")


def edge(phase, begin, store, end, old, new):
    return [
        (f"{EDGE_TAG}v=1 generation=1 attempt=1 phase={phase} addr=2010f00c"
         f" begin={begin} store={store} end={end} attempted=1 verified=1"),
        pair(phase, "before", begin + 10, store - 10, old),
        pair(phase, "after", store + 10, end - 10, new),
    ]


def fixture(pre=LIVE):
    rows = []
    for line in trace((pre, STATIC, LIVE)):
        if line.startswith("S31_MAC_RX_WINDOW outcome="):
            rows.extend(edge("SET", 2_000_000, 2_000_100, 2_000_200, 0, 1))
            rows.extend(edge("RESTORE", 212_000_000, 212_000_100, 212_000_200, 1, 0))
            rows.append(
                f"{RESULT_TAG}v=1 generation=1 attempt=1 outcome=verified"
                " fe_released=1900000 rx_start=2500000 disabled=211000000 fe_inverse=213000000")
        if line.startswith("S31_RX_PHY_SNAPSHOT"):
            fields, raw = line.rsplit(" raw=", 1)
            words = raw.split("/")
            words[11] = f"{MAP:08x}"
            line = fields + " raw=" + "/".join(words)
        if line.startswith("S31_RX_LP_ROUTE") and "phase=POST" in line:
            line = line.replace("raw=00000000", "raw=00000001")
        rows.append(line)
        if line.startswith("S31_RX_TIMG0"):
            phase = line.split("phase=", 1)[1].split()[0]
            ns = int(line.split(" ns=", 1)[1].split()[0])
            rows.append(pair(phase, "sample", ns + 300, ns + 400, int(phase != "PRE")))
    return rows


class D71ValidatorTest(unittest.TestCase):
    def test_exact_profile_and_backward_compatibility(self):
        log = "\n".join(fixture())
        self.assertEqual(validate(log, base), dict(PRE=LIVE, POST_RX=STATIC, POST_WINDOW=LIVE))
        with self.assertRaises(RuntimeError):
            validate_legacy(log, base)
        old = "\n".join(trace((LIVE, STATIC, LIVE)))
        self.assertEqual(validate_legacy(old, base)[0], "LIVE_OBSERVED")
        with self.assertRaises(RuntimeError):
            validate(old, base)

    def test_movement_in_other_phases_cannot_qualify_pre(self):
        with self.assertRaisesRegex(RuntimeError, "movement within PRE"):
            validate("\n".join(fixture(STATIC)), base)

    def test_missing_duplicate_and_mutated_evidence(self):
        lines = fixture()
        tags = (EDGE_TAG, PAIR_TAG, RESULT_TAG)
        for i, line in enumerate(lines):
            if not line.startswith(tags):
                continue
            with self.subTest(line=line.split(" raw_le=")[0]):
                for replacement in ([], [line, line], [line.replace("attempt=1", "attempt=2")],
                                    [line.replace("generation=1", "generation=2")]):
                    with self.assertRaises(RuntimeError):
                        validate("\n".join(lines[:i] + replacement + lines[i + 1:]), base)

    def test_exact_paired_words_and_order(self):
        lines = fixture()
        i = next(i for i, line in enumerate(lines) if "phase=SET side=before" in line)
        head, raw = lines[i].split("raw_le=")
        word = raw.split("/")[0]
        mutations = [head + "raw_le=" + word + "/" + "f" + word[1:]]
        for j in range(0, len(word), 8):
            changed = word[:j] + f"{int(word[j:j+2], 16) ^ 1:02x}" + word[j+2:]
            mutations.append(head + "raw_le=" + changed + "/" + changed)
        for changed in mutations:
            with self.assertRaises(RuntimeError):
                validate("\n".join(lines[:i] + [changed] + lines[i + 1:]), base)
        for old, new in (("store=2000100", "store=1000100"), ("attempted=1 verified=1", "attempted=1 verified=0"),
                         ("disabled=211000000", "disabled=214000000"),
                         ("fe_released=1900000", "fe_released=900000"),
                         ("addr=2010f00c", "addr=2010f018")):
            with self.assertRaises(RuntimeError):
                validate("\n".join(lines).replace(old, new, 1), base)


if __name__ == "__main__":
    unittest.main()
