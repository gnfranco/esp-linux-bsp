#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Synthetic D78 evidence and negative cases."""
import unittest

from test_validate_d75 import ID, base, trace as d75_trace
from validate_d78 import TAG, validate


def trace(low=8):
    rows = d75_trace()
    index = next(i for i, row in enumerate(rows) if row.startswith("S31_D75_MPDU ")) + 1
    rows.insert(index, f"{TAG}{ID}phase=POST_WINDOW addr=20104314 mask=000003ff "
                "mpdu_begin=210500020 mpdu_end=210500030 brx_begin=210500040 brx_end=210500050 "
                f"cutoff=335500000 mpdu_read=1 brx_read=1 valid=1 word={0x10000 | low:08x} "
                f"low10={low:03x} pre_guard=1 post_guard=1 mpdu_map=ok brx_map=ok reason=ok")
    return rows, index


class D78Test(unittest.TestCase):
    def test_paired_values(self):
        for low in (0, 1, 8, 1022, 1023):
            with self.subTest(low=low):
                self.assertEqual(validate("\n".join(trace(low)[0]), base), low)

    def test_mmc_printk_interleaving(self):
        rows, i = trace()
        rows.insert(i, "[  114.352302] dwmmc_esp32s31 20342000.mmc: Unexpected interrupt latency")
        self.assertEqual(validate("\n".join(rows), base), 8)
        rows[i] += " unrelated"
        with self.assertRaises(RuntimeError):
            validate("\n".join(rows), base)

    def test_record_defects(self):
        rows, i = trace()
        row = rows[i]
        for bad in (rows[:i] + rows[i + 1:], rows[:i] + [row] + rows[i:],
                    rows[:i - 1] + [row, rows[i - 1]] + rows[i + 1:],
                    rows[:i] + [row + " extra"] + rows[i + 1:]):
            with self.assertRaises(RuntimeError):
                validate("\n".join(bad), base)

    def test_invalid_evidence(self):
        rows, i = trace()
        for old, new in (
                ("v=1", "v=2"), ("generation=1", "generation=2"), ("attempt=1", "attempt=2"),
                ("POST_WINDOW", "POST_RX"), ("20104314", "20104310"),
                ("000003ff", "0000ffff"), ("brx_read=1", "brx_read=0"),
                ("mpdu_read=1", "mpdu_read=0"), ("valid=1", "valid=0"),
                ("mpdu_begin=210500020", "mpdu_begin=210500009"),
                ("mpdu_end=210500030", "mpdu_end=210500041"),
                ("brx_end=210500050", "brx_end=210500091"),
                ("cutoff=335500000", "cutoff=335500001"),
                ("word=00010008 low10=008", "word=ffffffff low10=3ff"),
                ("low10=008", "low10=009"), ("pre_guard=1", "pre_guard=0"),
                ("post_guard=1", "post_guard=0"), ("brx_map=ok", "brx_map=map"),
                ("mpdu_map=ok", "mpdu_map=claim"), ("reason=ok", "reason=between-loads")):
            with self.subTest(old=old), self.assertRaises(RuntimeError):
                validate("\n".join(rows[:i] + [rows[i].replace(old, new)] + rows[i + 1:]), base)

    def test_terminal_identity_and_order(self):
        rows, i = trace()
        j = next(j for j, row in enumerate(rows) if row.startswith("S31_MAC_CLOCK_RESET_REQUIRED "))
        self.assertGreater(j, i)
        for bad in (rows[:j] + [rows[j].replace("generation=1", "generation=9")] + rows[j + 1:],
                    rows[:i] + [rows[j]] + rows[i:j] + rows[j + 1:]):
            with self.assertRaises(RuntimeError):
                validate("\n".join(bad), base)

    def test_d75_contract(self):
        log = "\n".join(trace()[0])
        for old, new in (
                ("session_ms=3000", "session_ms=1625"),
                ("word=00000000 low16=0000", "word=ffffffff low16=ffff"),
                ("after=00000002/00000002", "after=00000000/00000000"),
                ("phase=DISABLE", "phase=SET"), ("phase=RESTORE", "phase=SET"),
                ("outcome=diagnostic-pass", "outcome=fail-stop")):
            with self.subTest(old=old), self.assertRaises(RuntimeError):
                validate(log.replace(old, new, 1), base)


if __name__ == "__main__":
    unittest.main()
