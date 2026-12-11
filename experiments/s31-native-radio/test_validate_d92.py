#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
import unittest
from test_validate_d90c import transcript, base
from validate_d92 import validate, EXPECTED

def fixture():
    rows=transcript().splitlines()
    def insert_before(token, records):
        idx=next(i for i,row in enumerate(rows) if token in row)
        rows[idx:idx]=records
    insert_before("S31_MAC_RX_RELEASE_STORE edge=release ", EXPECTED[:2])
    insert_before("S31_MAC_RX_WINDOW_RAW phase=after ", EXPECTED[2:4])
    insert_before("S31_MAC_RX_WINDOW outcome=", EXPECTED[4:])
    return "\n".join(rows)

class D92Test(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(validate(fixture(),base)[0],8)
    def test_each_record_required(self):
        log=fixture()
        for row in EXPECTED:
            with self.subTest(row=row):
                with self.assertRaises(RuntimeError):
                    validate(log.replace(row+"\n",""),base)
                with self.assertRaises(RuntimeError):
                    validate(log.replace(row,row+"\n"+row),base)
    def test_mutation(self):
        log=fixture()
        for a,b in (("from=00280100 to=00280101","from=00280100 to=08280101"),
                    ("pair=00280101/00280101","pair=00280101/00280100"),
                    ("restore=1/1","restore=1/0")):
            with self.assertRaises(RuntimeError):
                validate(log.replace(a,b),base)
    def test_order(self):
        log=fixture()
        for row in EXPECTED[:4]:
            with self.assertRaises(RuntimeError):
                validate(row+"\n"+log.replace(row+"\n",""),base)
    def test_legacy_rejected(self):
        with self.assertRaises(RuntimeError):
            validate(transcript(),base)

if __name__=="__main__":
    unittest.main()
