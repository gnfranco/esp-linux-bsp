#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise strict D73 validation with synthetic worker records."""
import unittest

from test_validate_d71 import LIVE, STATIC, base
from test_validate_d72 import gate_edge, gate_pair, trace as d72_trace
from validate_d72 import validate as validate_d72
from validate_d73 import ADMISSION_TAG, EDGE_TAG, PAIR_TAG, validate


def trace(pre=LIVE):
    rows = [ADMISSION_TAG + "local_us=3000000 session_ms=3500"]
    for line in d72_trace(pre):
        if line.startswith("S31_D72_EDGE ") and "phase=SET " in line:
            for phase, stamp, old, new in (("SET", 2_200_000, 5, 7),
                                           ("RESTORE", 211_200_000, 7, 5)):
                rows.extend(row.replace("D72", "D73") for row in gate_edge(phase, stamp, old, new))
        if "phase=POST" in line:
            if line.startswith("S31_D71_PAIR "):
                line = gate_pair(line, 7)
            elif line.startswith("S31_RX_PHY_SNAPSHOT "):
                head, raw = line.split(" raw=")
                words = raw.split("/")
                words[10] = "00000007"
                line = head + " raw=" + "/".join(words)
        rows.append(line)
    return rows


class D73ValidatorTest(unittest.TestCase):
    def test_exact_profile_and_legacy_exclusion(self):
        self.assertEqual(validate("\n".join(trace()), base),
                         dict(PRE=LIVE, POST_RX=STATIC, POST_WINDOW=LIVE))
        for rows in (trace(), d72_trace() + [trace()[0]]):
            with self.assertRaises(RuntimeError):
                validate_d72("\n".join(rows), base)
        for rows in (d72_trace(), trace(STATIC)):
            with self.assertRaises(RuntimeError):
                validate("\n".join(rows), base)

    def test_missing_duplicate_and_misplaced_records(self):
        rows = trace()
        for i, line in enumerate(rows):
            if line.startswith((EDGE_TAG, PAIR_TAG, ADMISSION_TAG)):
                for alternate in ([], [line, line], [line + " extra"]):
                    with self.subTest(line=line, alternate=alternate):
                        with self.assertRaises(RuntimeError):
                            validate("\n".join(rows[:i] + alternate + rows[i + 1:]), base)
        for i in range(len(rows) - 1):
            if rows[i].startswith((EDGE_TAG, PAIR_TAG)):
                alternate = rows.copy()
                alternate[i:i + 2] = reversed(alternate[i:i + 2])
                with self.assertRaises(RuntimeError):
                    validate("\n".join(alternate), base)
        with self.assertRaises(RuntimeError):
            validate("\n".join(rows + ["S31_D73_UNKNOWN v=1"]), base)

    def test_mmc_printk_interleaving(self):
        rows = trace()
        warning = "[  114.352302] dwmmc_esp32s31 20342000.mmc: Unexpected interrupt latency"
        # Confirm both deferred edge adjacency and snapshot adjacency.
        for tag in ("S31_D71_EDGE ", "S31_D73_PAIR ", "S31_RX_LP_ROUTE "):
            index = next(i for i, line in enumerate(rows) if line.startswith(tag)
                         and (tag != "S31_D71_EDGE " or "phase=RESTORE " in line))
            alternate = rows[:index] + [warning] + rows[index:]
            self.assertEqual(validate("\n".join(alternate), base),
                             dict(PRE=LIVE, POST_RX=STATIC, POST_WINDOW=LIVE))
            with self.assertRaises(RuntimeError):
                validate("\n".join(rows[:index] + [warning + " S31_D73_UNKNOWN"] + rows[index:]), base)

    def test_exact_paired_words(self):
        for i, line in enumerate(rows := trace()):
            if not line.startswith(PAIR_TAG):
                continue
            head, raw = line.split("raw_le=")
            word = raw.split("/")[0]
            for j in range(0, len(word), 8):
                bad = word[:j] + f"{int(word[j:j + 2], 16) ^ 1:02x}" + word[j + 2:]
                for pair in (f"{bad}/{word}", f"{bad}/{bad}"):
                    with self.subTest(pair=pair):
                        with self.assertRaises(RuntimeError):
                            validate("\n".join(rows[:i] + [head + "raw_le=" + pair] + rows[i + 1:]),
                                     base)

    def test_identity_chronology_and_admission(self):
        log = "\n".join(trace())
        for old, new in (("begin=2200000", "begin=2099999"),
                         ("end=2200200", "end=2500001"),
                         ("begin=211200000", "begin=210999999"),
                         ("end=211200200", "end=211500001"),
                         ("store=2200100", "store=2200001"),
                         ("local_us=3000000", "local_us=2451000"),
                         ("session_ms=3500", "session_ms=2451"),
                         ("00000007/66660000", "00000005/66660000")):
            with self.subTest(old=old):
                self.assertIn(old, log)
                with self.assertRaises(RuntimeError):
                    validate(log.replace(old, new, 1), base)
        header = next(row for row in trace() if row.startswith(EDGE_TAG))
        for old, new in (("generation=1", "generation=2"), ("attempt=1", "attempt=2"),
                         ("phase=SET", "phase=RESTORE"), ("2010f018", "2010f01c"),
                         ("attempted=1", "attempted=0"), ("verified=1", "verified=0")):
            with self.subTest(old=old):
                with self.assertRaises(RuntimeError):
                    validate(log.replace(header, header.replace(old, new)), base)


if __name__ == "__main__":
    unittest.main()
