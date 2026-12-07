#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Synthetic D74 observer traces layered on the D73 fixture."""
from contextlib import redirect_stdout
from io import StringIO
import unittest

from test_validate_d73 import base, trace
from validate_d74 import TAG, report, validate


def observation(phase, begin, word):
    return (f"{TAG} v=1 generation=1 attempt=1 phase={phase} addr=2010430c"
            f" begin={begin} end={begin + 100} cutoff={begin + 125_000_000}"
            f" attempted=1 read=1 valid=1 word={word:08x} low16={word & 0xffff:04x}"
            f" local_ns={3_000_000_000 - begin} session_ms=3000"
            " pre_guard=1 post_guard=1 reason=ok")


def fixture(early=6, late=33):
    rows = trace()
    index = max(i for i, row in enumerate(rows) if row.startswith("S31_D71_PAIR ")) + 1
    rows[index:index] = [observation("POST_RX", 10_000_400, early),
                         observation("POST_WINDOW", 210_001_400, late)]
    return rows, index


class D74ValidatorTest(unittest.TestCase):
    def assert_rejected(self, rows):
        with self.assertRaises(RuntimeError):
            validate("\n".join(rows), base)

    def test_motion(self):
        for early, late, expected in ((6, 33, "RISING"), (0, 0, "FLAT"),
                                      (5, 0, "FALL_OR_WRAP"), (0xfffe, 0xffff, "CEILING"),
                                      (0xffff, 0, "CEILING"), (0, 0xfffe, "RISING")):
            with self.subTest(early=early, late=late):
                self.assertEqual(validate("\n".join(fixture(early, late)[0]), base),
                                 (expected, early, late))

    def test_report(self):
        for late, interpretation in ((33, "MAC_STAT_ACTIVITY"), (6, "INCONCLUSIVE")):
            with self.subTest(late=late):
                result = validate("\n".join(fixture(6, late)[0]), base)
                output = StringIO()
                with redirect_stdout(output):
                    report(result)
                self.assertIn(f"D74_MPDU_OBSERVER_DIAGNOSTIC_PASS MAC_STAT={result[0]}",
                              output.getvalue())
                self.assertIn(f"interpretation={interpretation}", output.getvalue())

    def test_records(self):
        rows, i = fixture()
        self.assert_rejected(trace())
        self.assert_rejected(rows[:i] + rows[i + 1:])
        self.assert_rejected(rows + [rows[i]])
        self.assert_rejected(rows + [TAG])
        self.assert_rejected(rows + ["S31_D74_UNKNOWN v=1"])
        self.assert_rejected(rows[:i] + list(reversed(rows[i:i + 2])) + rows[i + 2:])
        for old, new in (("addr=2010430c", "addr=20104308"), ("generation=1", "generation=2"),
                         ("attempt=1", "attempt=2"), ("phase=POST_RX", "phase=POST_WINDOW"),
                         ("attempted=1", "attempted=0"), ("read=1", "read=0"),
                         ("valid=1", "valid=0"), ("pre_guard=1", "pre_guard=0"),
                         ("post_guard=1", "post_guard=0"), ("reason=ok", "reason=post-guard"),
                         ("word=00000006 low16=0006", "word=ffffffff low16=ffff"),
                         ("low16=0006", "low16=0007"), ("reason=ok", "reason=ok extra"),
                         ("begin=10000400", "begin=10000399"), ("end=10000500", "end=10000400"),
                         ("end=10000500", "end=10000399"), ("end=10000500", "end=210001000"),
                         ("cutoff=135000400", "cutoff=135000401"),
                         ("session_ms=3000", "session_ms=2201"),
                         ("local_ns=2989999600", "local_ns=2201000000"),
                         ("local_ns=2989999600", "local_ns=2989999601")):
            with self.subTest(old=old, new=new):
                self.assertIn(old, rows[i])
                self.assert_rejected(rows[:i] + [rows[i].replace(old, new)] + rows[i + 1:])
        self.assert_rejected(rows[:i + 1] + [
            rows[i + 1].replace("end=210001500", "end=211000000")] + rows[i + 2:])

    def test_late_reserve_and_deferred_order(self):
        rows, i = fixture()
        late = rows[i + 1]
        for old, new in (("session_ms=3000", "session_ms=1125"),
                         ("local_ns=2789998600", "local_ns=1125000000"),
                         ("begin=210001400", "begin=210001399")):
            self.assertIn(old, late)
            self.assert_rejected(rows[:i + 1] + [late.replace(old, new)] + rows[i + 2:])
        self.assert_rejected(rows[:i - 1] + [rows[i], rows[i - 1]] + rows[i + 1:])

    def test_minimum_admitted_reserves(self):
        rows, i = fixture()
        deadline = 10_000_400 + 2_201_000_001
        rows[i] = rows[i].replace("2989999600", "2201000001").replace("session_ms=3000",
                                                                     "session_ms=2202")
        rows[i + 1] = rows[i + 1].replace("2789998600", str(deadline - 210_001_400)).replace(
            "session_ms=3000", "session_ms=1126")
        self.assertEqual(validate("\n".join(rows), base), ("RISING", 6, 33))

    def test_d73_qualification_and_mmc_exception(self):
        rows, i = fixture()
        warning = "[  114.352302] dwmmc_esp32s31 20342000.mmc: Unexpected interrupt latency"
        self.assertEqual(validate("\n".join(rows[:i] + [warning] + rows[i:]), base),
                         ("RISING", 6, 33))
        for old, new in (("analog_restored=1", "analog_restored=0"),
                         ("001be7ff", "0038e7ff"),
                         ("phase=POST_RX ns=10000000 valid=1ffff",
                          "phase=POST_RX ns=10000000 valid=0ffff")):
            log = "\n".join(rows)
            with self.subTest(old=old):
                self.assertIn(old, log)
                self.assert_rejected(log.replace(old, new).splitlines())


if __name__ == "__main__":
    unittest.main()
