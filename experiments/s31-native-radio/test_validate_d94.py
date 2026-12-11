#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
import unittest
from test_validate_d90c import base, transcript
from test_validate_d92 import fixture as d92_fixture
from test_validate_d93 import fixture as d93_fixture
from validate_d92 import validate as validate_d92, EXPECTED
from validate_d93 import validate as validate_d93
from validate_d94 import validate

class D94Test(unittest.TestCase):
    def test_exact(self):
        log=d93_fixture(d92_fixture())
        self.assertEqual(validate(log,base),(8,[(0,0,0)]*4))
        for old in (validate_d92,validate_d93):
            with self.assertRaises(RuntimeError):
                old(log,base)
    def test_requires_both(self):
        for log in (transcript(),d92_fixture(),d93_fixture(transcript())):
            with self.assertRaises(RuntimeError):
                validate(log,base)
    def test_edge_mutations(self):
        log=d93_fixture(d92_fixture())
        for row in EXPECTED:
            with self.assertRaises(RuntimeError):
                validate(log.replace(row+"\n",""),base)
            with self.assertRaises(RuntimeError):
                validate(log.replace(row,row+"\n"+row),base)
        for old,new in (("pair=8805b000/8805b000","pair=8005b000/8805b000"),
                        ("after=0005b000/0005b000","after=0805b000/0805b000"),
                        ("pair=00280101/00280101","pair=00280101/00280100")):
            self.assertIn(old,log)
            with self.assertRaises(RuntimeError):
                validate(log.replace(old,new,1),base)
    def test_order(self):
        log=d93_fixture(d92_fixture())
        for row in EXPECTED[:4]:
            with self.assertRaises(RuntimeError):
                validate(row+"\n"+log.replace(row+"\n",""),base)
if __name__=="__main__":
    unittest.main()
