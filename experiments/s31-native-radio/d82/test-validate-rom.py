#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
import importlib.util
from pathlib import Path
import unittest
spec = importlib.util.spec_from_file_location("rom", Path(__file__).with_name("validate-rom.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def trace():
    return ["D82_ROM_CHIP 00000020 ECO 00000000",
            f"D82_ROM_CALL {m.CALLER:08x} {m.RAW:08x}",
            f"D82_ROM_TARGET {m.TARGET:08x}"] + [
                f"D82_ROM_WORD {m.TARGET+4*i:08x} {i:08x}" for i in range(m.WORDS)] + ["D82_ROM_READ_COMPLETE"]

class TestRom(unittest.TestCase):
    def assert_bad(self, rows):
        with self.assertRaises(ValueError):
            m.validate("\n".join(rows))
    def test_valid(self):
        body = m.validate("\n".join(trace()))
        self.assertEqual(len(body), 512)
        self.assertEqual(body[-4:], b"\x7f\x00\x00\x00")
    def test_chip(self):
        r=trace(); r[0]=r[0].replace("ECO 00000000","ECO 00000001"); self.assert_bad(r)
    def test_call(self):
        for caller, raw in ((m.CALLER+4,m.RAW),(m.CALLER,m.RAW^0x80),(m.CALLER,m.RAW^0x1000)):
            r=trace(); r[1]=f"D82_ROM_CALL {caller:08x} {raw:08x}"; self.assert_bad(r)
    def test_target(self):
        r=trace(); r[2]=f"D82_ROM_TARGET {m.TARGET+4:08x}"; self.assert_bad(r)
    def test_words(self):
        r=trace(); r[3],r[4]=r[4],r[3]; self.assert_bad(r)
        r=trace(); r[4]=r[3]; self.assert_bad(r)
        r=trace(); r[3]=r[3].replace("D82_ROM_WORD","D82_ROM_BAD"); self.assert_bad(r)
    def test_count(self):
        r=trace(); self.assert_bad(r[:3]+r[4:]); self.assert_bad(r[:4]+r[3:])
    def test_completion(self):
        r=trace(); self.assert_bad(r[:-1]); r[-1]+=" extra"; self.assert_bad(r)

if __name__=="__main__":
    unittest.main()
