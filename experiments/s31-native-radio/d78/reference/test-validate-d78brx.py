#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
import contextlib
import io
import runpy
from pathlib import Path
import unittest

first = runpy.run_path(str(Path(__file__).with_name("validate-d78brx.py")))["first"]
N = dict(window_begin_us=100, window_end_us=400100,
         first_beacon_us=1000, last_beacon_us=9000, beacons=2)
RAW = ("D78BRX_RAW attempted=1 called=1 pre=1 post=1 begin_us=1900 "
       "end_us=1910 before=1 after=1 clk_pre=0038e7ff rst_pre=00000000 "
       "clk_post=0038e7ff rst_post=00000000 addr=20104314 word=abcd0019")
SDK = ("D78BRX_SDK attempted=1 called=1 pre=1 post=1 status=0 "
       "begin_us=1920 end_us=1940 before=1 after=1 clk_pre=0038e7ff "
       "rst_pre=00000000 clk_post=0038e7ff rst_post=00000000 "
       "mpdu=99 end=99 data=0 agc=0 brx=25 nrx=0")
TAIL = "D78BRX_BEACONS first=1000 second=9000 third=0"
CAP = "\n".join((RAW, SDK, TAIL))

class ParserTest(unittest.TestCase):
    def run_capture(self, capture, n=N):
        with contextlib.redirect_stdout(io.StringIO()):
            return first(capture, n)

    def test_strict_positive_mask_and_field(self):
        self.assertTrue(self.run_capture(CAP))
        self.assertTrue(self.run_capture(CAP.replace("abcd0019", "00000419")))
        self.assertTrue(self.run_capture(CAP.replace("mpdu=99", "mpdu=0")))
        self.assertFalse(self.run_capture(CAP.replace("brx=25", "brx=99")))

    def test_nonpositive_or_mismatch(self):
        for v in (0, 1023, 26):
            word=f"{v:08x}"
            sdk_value = v if v!=26 else 25
            with self.subTest(v=v):
                self.assertFalse(self.run_capture(CAP.replace("abcd0019",word)
                                                .replace("brx=25", f"brx={sdk_value}")))

    def test_missing_later_beacon(self):
        self.assertFalse(self.run_capture(CAP.replace("second=9000","second=0"),
                         dict(N, beacons=1, last_beacon_us=1000)))
        self.assertFalse(self.run_capture(CAP.replace("second=9000","second=1930"),
                         dict(N, last_beacon_us=1930)))

    def test_malformed_or_unsafe(self):
        for bad in (
            CAP.replace("20104314","2010430c"),
            CAP.replace("pre=1","pre=0",1),
            CAP.replace("post=1","post=0",1),
            CAP.replace("clk_post=0038e7ff","clk_post=0038e7fe",1),
            CAP.replace("rst_pre=00000000","rst_pre=00000100",1),
            CAP.replace("before=1","before=2",1),
            CAP.replace("abcd0019","ffffffff"),
            CAP.replace("begin_us=1900","begin_us=999"),
            CAP.replace("begin_us=1920","begin_us=1800"),
            CAP.replace("begin_us=1920 end_us=1940","begin_us=3000 end_us=3010"),
            CAP.replace("brx=25","brx=1024"),
            CAP+"\n"+RAW,
            CAP.replace("status=0","status=1"),
            CAP.replace("end_us=1910","end_us=3000"),
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.run_capture(bad)

    def test_sdk_completion_margin(self):
        n = dict(N, last_beacon_us=390000)
        late = CAP.replace("begin_us=1900 end_us=1910","begin_us=379500 end_us=379510")
        late = late.replace("begin_us=1920 end_us=1940","begin_us=379900 end_us=380200")
        late = late.replace("second=9000","second=390000")
        with self.assertRaises(ValueError):
            self.run_capture(late,n)

if __name__ == "__main__":
    unittest.main()
