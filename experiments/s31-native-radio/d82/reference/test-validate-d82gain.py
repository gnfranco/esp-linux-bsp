#!/usr/bin/env python3
"""Synthetic coverage for the D82 observation records."""
import runpy
import unittest
from pathlib import Path


validate = runpy.run_path(str(Path(__file__).with_name("validate-d82gain.py")))["validate"]
CAPTURE = """D68C v1 phase=PRE begin_us=200 end_us=300 attempted=1ffff valid=1ffff
D82GAIN_SETUP end_us=100 primary=7 second=0 enabled=0
D82GAIN_PRE sampled=1 begin_us=301 end_us=302 pair_match=1 default_match=1 index0=79 index1=42 bit9=1
D82GAIN_LIVE sampled=1 begin_us=2001 end_us=2002 pair_match=1 default_match=1 index0=79 index1=42 bit9=1
D82GAIN_BRACKET before=1 after=1 phase_match=1 first=2000 second=102000 third=0
D68C window_begin_us=1000 window_end_us=401000 enable_begin_us=303 disable_begin_us=401001 disable_end_us=401002 first_beacon_us=2000 last_beacon_us=102000 bad_metadata=0 other_mgmt=0 beacons=2 saturated=0 timing_ok=1 vectors_ok=1 channel_ok=1
"""


class GainTests(unittest.TestCase):
    def reject_changes(self, reason, changes):
        for old, new in changes:
            with self.subTest(old=old, new=new):
                self.assertIn(old, CAPTURE)
                with self.assertRaisesRegex(ValueError, reason):
                    validate(CAPTURE.replace(old, new))

    def test_interpretations(self):
        for bit9, marker in ((1, "generation_completion_marker_may_be_retained"),
                              (0, "clear_inconclusive")):
            for index, bootstrap in ((42, "lower_index_nonbootstrap"),
                                     (79, "79/79_bootstrap_compatible")):
                with self.subTest(bit9=bit9, index=index):
                    capture = CAPTURE.replace("index1=42 bit9=1", f"index1={index} bit9={bit9}")
                    result = validate(capture.replace("default_match=1", "default_match=0"))
                    self.assertIn(f"{marker} {bootstrap}", result)
                    self.assertIn("default_match=0", result)

    def test_setup_and_missing_phase(self):
        self.reject_changes("setup", [("primary=7", "primary=6"), ("enabled=0", "enabled=1"),
                                      ("end_us=100", "end_us=201")])
        self.reject_changes("LIVE sample missing", [("LIVE sampled=1", "LIVE sampled=0")])
        with self.assertRaisesRegex(ValueError, "setup readback refused"):
            validate("D82GAIN_REFUSED setup_readback\n")

    def test_timing(self):
        self.reject_changes("duration", [("end_us=302", "end_us=300"),
                                         ("end_us=2002", "end_us=3002")])
        self.reject_changes("PRE setup/enable timing", [("enable_begin_us=303", "enable_begin_us=301"),
                                                        ("begin_us=301", "begin_us=299")])
        self.reject_changes("window timing", [("window_end_us=401000", "window_end_us=401001")])
        self.assertIn("D82GAIN_PASS", validate(CAPTURE.replace("end_us=2002", "end_us=3001")))
        late = CAPTURE.replace("begin_us=2001 end_us=2002", "begin_us=380999 end_us=381000")
        late = late.replace("second=102000", "second=381001").replace("last_beacon_us=102000",
                                                                     "last_beacon_us=381001")
        with self.assertRaisesRegex(ValueError, "deadline margin"):
            validate(late)
        self.assertIn("D82GAIN_PASS", validate(late.replace("end_us=381000", "end_us=380999")))

    def test_pair_and_phase_mismatch(self):
        self.reject_changes("inner mismatch", [("pair_match=1", "pair_match=0")])
        self.reject_changes("PRE/LIVE mismatch", [("phase_match=1", "phase_match=0")])
        for old, new in (("default_match=1", "default_match=0"),
                         ("index1=42", "index1=43"), ("bit9=1", "bit9=0")):
            with self.subTest(field=old):
                with self.assertRaisesRegex(ValueError, "PRE/LIVE mismatch"):
                    validate(CAPTURE.replace(old, new, 1))

    def test_beacon_bracket(self):
        self.reject_changes("beacon counts", [("before=1", "before=0"), ("after=1", "after=2")])
        self.reject_changes("beacon bracket", [("beacons=2", "beacons=1"),
                                              ("second=102000", "second=2002"),
                                              ("first=2000", "first=2001"),
                                              ("last_beacon_us=102000", "last_beacon_us=401000")])
        self.reject_changes("beacon timeline", [("third=0", "third=102001"), ("beacons=2", "beacons=3")])
        third = CAPTURE.replace("third=0", "third=202000").replace("beacons=2", "beacons=3")
        self.assertIn("D82GAIN_PASS", validate(third.replace("last_beacon_us=102000",
                                                           "last_beacon_us=202000")))

    def test_flag_and_field_encoding(self):
        self.reject_changes("flags", [("sampled=1", "sampled=2"), ("pair_match=1", "pair_match=2"),
                                      ("default_match=1", "default_match=2"), ("bit9=1", "bit9=512")])
        self.reject_changes("field", [("bit9=1", "bit9=+1"), ("bit9=1", "bit9=١"),
                                      ("default_match=1", "raw_input=191")])

    def test_duplicates_and_missing_records(self):
        for line in CAPTURE.splitlines():
            with self.subTest(tag=line.split()[0]):
                with self.assertRaises(ValueError):
                    validate(CAPTURE + line + "\n")
                with self.assertRaises(ValueError):
                    validate(CAPTURE.replace(line + "\n", ""))

    def test_index_range(self):
        self.reject_changes("index range", [("index0=79", "index0=80"), ("index1=42", "index1=255")])

    def test_fault(self):
        with self.assertRaisesRegex(ValueError, "fault in reference"):
            validate("Guru Meditation\n" + CAPTURE)


if __name__ == "__main__":
    unittest.main()
