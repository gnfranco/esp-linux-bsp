#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise D93's exact CTRL endpoints and inherited D90-C checks."""
import unittest

from test_validate_d90c import base, transcript
from test_validate_d92 import fixture as d92_fixture
from validate_d90c import validate as validate_d90c
from validate_d93 import validate

ACTIVE_FIELDS = (
    "value=8005b000",
    "pair=8005b000/8005b000",
    "before=8005b000/8005b000",
)


def fixture(log):
    for field in ACTIVE_FIELDS:
        log = log.replace(field, field.replace("8005b000", "8805b000"))
    return log


class D93Test(unittest.TestCase):
    def test_explicit_profile(self):
        log = fixture(transcript())
        self.assertEqual(validate(log, base), (8, [(0, 0, 0)] * 4))
        with self.assertRaises(RuntimeError):
            validate_d90c(log, base)
        with self.assertRaises(RuntimeError):
            validate(fixture(d92_fixture()), base)

    def test_exact_ctrl_words(self):
        log = fixture(transcript())
        for field in (*ACTIVE_FIELDS, "value=0005b000", "after=0005b000/0005b000"):
            expected = field.replace("8005b000", "8805b000")
            self.assertIn(expected, log)
            word = expected.split("=")[1].split("/")[0]
            for wrong in {"8005b000", "0805b000", "0005b000", "8805b000"} - {word}:
                with self.subTest(field=field, wrong=wrong):
                    with self.assertRaises(RuntimeError):
                        validate(log.replace(expected, expected.replace(word, wrong, 1), 1), base)

    def test_ctrl_records_unique_and_required(self):
        log = fixture(transcript())
        for row in log.splitlines():
            if row.startswith(("S31_MAC_RX_WINDOW_STORE ", "S31_D75_ENABLE ")) or (
                row.startswith("S31_D75_EDGE ") and "phase=DISABLE" in row
            ):
                with self.subTest(row=row):
                    with self.assertRaises(RuntimeError):
                        validate(log.replace(row + "\n", ""), base)
                    with self.assertRaises(RuntimeError):
                        validate(log.replace(row, row + "\n" + row), base)

    def test_inherited_geometry_and_terminal_checks(self):
        for log in (transcript(2216, 2216), transcript(length=1701),
                    transcript().replace("pinned=1", "pinned=0"),
                    transcript().replace("reset_required=1", "reset_required=0")):
            with self.assertRaises(RuntimeError):
                validate(fixture(log), base)


if __name__ == "__main__":
    unittest.main()
