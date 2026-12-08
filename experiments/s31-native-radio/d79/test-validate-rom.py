#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
import importlib.util
from pathlib import Path
import unittest
spec = importlib.util.spec_from_file_location("rom", Path(__file__).with_name("validate-rom.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def jal(delta):
    d = delta & 0x1fffff
    return ((d >> 20) << 31) | (((d >> 1) & 1023) << 21) | (((d >> 11) & 1) << 20) | (((d >> 12) & 255) << 12) | 0x6f

def trace(targets=(m.LO + 2, m.LO + 0x10000)):
    rows = ["D79_ROM_CHIP 00000020 ECO 00000000"]
    for entry, target in zip(m.ENTRIES, targets):
        rows += [f"D79_ROM_ENTRY {entry:08x} {jal(target-entry):08x}", f"D79_ROM_TARGET {entry:08x} {target:08x}"]
        rows += [f"D79_ROM_WORD {entry:08x} {(target & ~3)+4*j:08x} 00000000" for j in range(m.WORDS)]
    return rows + ["D79_ROM_READ_COMPLETE"]

class TestRom(unittest.TestCase):
    def test_valid(self):
        results=m.validate("\n".join(trace()))
        self.assertEqual([len(x[2]) for x in results], [510,512])
    def test_malformed(self):
        for old,new in (("ECO 00000000","ECO 00000001"),("D79_ROM_ENTRY 2f800d98","D79_ROM_ENTRY 2f800d9c"),("D79_ROM_TARGET 2f800d98 2f800002","D79_ROM_TARGET 2f800d98 2f800004"),("D79_ROM_WORD 2f800d98 2f800000","D79_ROM_WORD 2f800d98 2f800004"),("D79_ROM_READ_COMPLETE","D79_ROM_READ_COMPLETE extra")):
            s="\n".join(trace())
            self.assertIn(old,s)
            with self.assertRaises(ValueError):
                m.validate(s.replace(old,new,1))
    def test_count(self):
        rows=trace()
        for bad in (rows[:-1],rows[:4]+rows[5:],rows[:4]+rows[3:]):
            with self.assertRaises(ValueError):
                m.validate("\n".join(bad))
    def test_overlap(self):
        rows=trace((m.LO+2,m.LO+128))
        self.assertEqual(len(m.validate("\n".join(rows))),2)
        i=next(i for i,row in enumerate(rows) if row.startswith("D79_ROM_WORD 2f800d9c 2f800080"))
        rows[i]=rows[i][:-1]+"1"
        with self.assertRaises(ValueError):
            m.validate("\n".join(rows))
    def test_target_bounds(self):
        entry=m.ENTRIES[0]
        for target in (m.LO-2,m.HI-508,m.HI):
            with self.assertRaises(ValueError):
                m.target_of(entry,jal(target-entry))
        with self.assertRaises(ValueError):
            m.target_of(entry,0x00000013)

if __name__=="__main__":
    unittest.main()
