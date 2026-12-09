#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Test explicit profile admission and exact D90-C descriptor geometry."""
import struct
import unittest

from test_validate_d78 import base, trace
from validate_d78 import validate as validate_d78
from validate_d90c import validate

DESC = "S31_MAC_RX_WINDOW_DESC "


def transcript(capacity=1700, length=1700):
    rows, _ = trace()
    for i, row in enumerate(rows):
        if not row.startswith(DESC):
            continue
        slot = int(row.split("index=")[1][0])
        pointers = (base + 48 + slot * 2216, base + (slot + 1) * 12 if slot < 3 else 0)
        before = struct.pack("<III", 0x80000000 | capacity << 14 | capacity, *pointers).hex()
        post_length = length if slot == 0 else capacity
        after = struct.pack("<III", 0x80000000 | post_length << 14 | capacity, *pointers).hex()
        rows[i] = f"{DESC}index={slot} before={before} after={after}/{after} nonzero=0/0"
    summary = next(i for i, row in enumerate(rows) if row.startswith("S31_MAC_RX_WINDOW outcome="))
    if length != capacity:
        rows[summary] = rows[summary].replace("no-frame-evidence changed_ctrl=0",
                                              "raw-candidate changed_ctrl=1")
    rows[summary:summary] = [
        f"S31_D88_TAIL index={i} before=0 a=0 b=0 classification=zero-baseline" for i in range(4)
    ]
    return "\n".join(rows)


class D90CTest(unittest.TestCase):
    def test_explicit_profile(self):
        self.assertEqual(validate(transcript(), base), (8, [(0, 0, 0)] * 4))
        self.assertEqual(validate_d78(transcript(2216, 2216), base), 8)
        with self.assertRaises(RuntimeError):
            validate_d78(transcript(), base)
        with self.assertRaises(RuntimeError):
            validate(transcript(2216, 2216), base)

    def test_length_bound(self):
        self.assertEqual(validate(transcript(length=0), base)[0], 8)
        with self.assertRaises(RuntimeError):
            validate(transcript(length=1701), base)

    def test_descriptor_mutations(self):
        log = transcript()
        before = struct.pack("<III", 0x81a906a4, base + 48 + 2216, base + 24).hex()
        for word, mask in ((0, 1), (0, 1 << 14), (1, 4), (2, 4)):
            fields = list(struct.unpack("<III", bytes.fromhex(before)))
            fields[word] ^= mask
            mutant = struct.pack("<III", *fields).hex()
            for old, new in ((f"before={before}", f"before={mutant}"),
                             (f"after={before}/{before}", f"after={mutant}/{mutant}"),
                             (f"after={before}/{before}", f"after={before}/{mutant}")):
                with self.subTest(word=word, mask=mask, old=old):
                    self.assertIn(old, log)
                    with self.assertRaises(RuntimeError):
                        validate(log.replace(old, new, 1), base)

    def test_tail_required(self):
        log = transcript()
        with self.assertRaises(RuntimeError):
            validate("\n".join(row for row in log.splitlines() if "index=3 before=0 a=0" not in row),
                     base)


if __name__ == "__main__":
    unittest.main()
