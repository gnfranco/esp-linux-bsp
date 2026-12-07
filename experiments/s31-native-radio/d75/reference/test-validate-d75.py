#!/usr/bin/env python3
"""Exercise the D75 CLI with synthetic reference UART records."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

VALIDATOR = Path(__file__).with_name("validate-d75.py")
SAMPLE = (
    "D75_BB_CFG attempted=1 read=1 pre=1 post=1 begin_us=2000 end_us=2010 "
    "before=1 after=1 clk_pre=0038e7ff rst_pre=00000000 clk_post=0038e7ff "
    "rst_post=00000000 addr=20109c18 words=00000002/00000002"
)
BEACONS = "D75_BEACONS first=1000 second=390000 third=0"


def capture():
    rows = [
        "private UART text: fixture-secret",
        "D68C idf=fixture phy=fixture chip_revision=0 xtal_hz=40000000 "
        "elf_sha256=12345678 primary=7 second=0 ps_set=ESP_OK ps_get=ESP_OK "
        "ps=0 bw_set=ESP_OK bw_get=ESP_OK bw=1",
    ]
    words = "/".join(["00000000"] * 10 + ["00000007"] + ["00000000"] * 6)
    for phase, begin, end in (("PRE", 50, 60), ("POST_RX", 80, 90),
                              ("POST_WINDOW", 400100, 400110)):
        times = f"begin_us={begin} end_us={end}"
        rows.extend([
            f"D68C v1 phase={phase} {times} attempted=1ffff valid=1ffff "
            f"reason=OK LOCK_UNKNOWN words={words}",
            f"D70_IDF_LP_ROUTE phase={phase} addr=2010f00c {times} valid=1 raw=00000001",
        ])
    rows.extend(
        f"D68C meta index={i} state=0 channel=7 second=0 sig_len=234 "
        "dump_len=238 fc=128 reject_mask=00" for i in range(2)
    )
    rows.extend([
        SAMPLE, BEACONS,
        "D68C window_begin_us=100 window_end_us=400100 enable_begin_us=70 "
        "disable_begin_us=400120 disable_end_us=400130 first_beacon_us=1000 "
        "last_beacon_us=390000 bad_metadata=0 other_mgmt=0 beacons=2 saturated=0 "
        "timing_ok=1 vectors_ok=1 channel_ok=1",
    ])
    return "\n".join(rows) + "\n"


class D75Test(unittest.TestCase):
    def run_capture(self, text):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "uart.log"
            path.write_bytes(text.encode())
            return subprocess.run(
                [sys.executable, str(VALIDATOR), str(path)],
                capture_output=True, text=True, check=False,
            )

    def assert_accept(self, text, word, state):
        result = self.run_capture(text)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout,
                         f"D75_REFERENCE_PASS WIFI_BB_CFG=0x{word} BIT1={state} LOCK_UNKNOWN\n")

    def test_both_bit_states_and_crlf(self):
        for word, state in (("00000000", "CLEAR"), ("00000002", "SET"),
                            ("80000004", "CLEAR"), ("80000006", "SET")):
            with self.subTest(word=word):
                text = capture().replace("00000002/00000002", f"{word}/{word}")
                self.assert_accept(text.replace("\n", "\r\n"), word, state)

    def test_additional_beacons(self):
        text = capture().replace("beacons=2", "beacons=3").replace(
            "second=390000 third=0", "second=380000 third=390000")
        self.assert_accept(text, "00000002", "SET")

    def assert_reject(self, text):
        result = self.run_capture(text)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "D75_FAIL invalid or unqualified capture\n")

    def test_invalid_sample_or_baseline(self):
        changes = [
            ("attempted=1 read=1", "attempted=0 read=0"),
            (" read=1 ", " read=0 "),
            (" pre=1 ", " pre=0 "),
            (" post=1 ", " post=0 "),
            ("clk_pre=0038e7ff", "clk_pre=0038e7fe"),
            ("clk_post=0038e7ff", "clk_post=ffffffff"),
            ("rst_post=00000000", "rst_post=00000001"),
            ("rst_pre=00000000", "rst_pre=00000001"),
            ("before=1", "before=0"),
            ("after=1", "after=2"),
            ("20109c18", "20109c1c"),
            ("00000002/00000002", "ffffffff/ffffffff"),
            ("00000002/00000002", "00000002/00000006"),
            ("00000002/00000002", "00000002/garbage"),
            ("begin_us=2000", "begin_us=999"),
            ("end_us=2010", "end_us=1999"),
            ("end_us=2010", "end_us=3001"),
            ("begin_us=2000 end_us=2010", "begin_us=380090 end_us=380100"),
            ("second=390000 third=0", "second=2010 third=0"),
            ("second=390000 third=0", "second=390001 third=0"),
            ("second=390000 third=0", "second=390000 third=1"),
            ("first=1000", "first=1001"),
            ("beacons=2", "beacons=1"),
            ("channel=7 second=0 sig_len", "channel=6 second=0 sig_len"),
            ("valid=1ffff reason=OK", "valid=1fffe reason=OK"),
            ("raw=00000001", "raw=00000000"),
            ("timing_ok=1", "timing_ok=0"),
        ]
        for original, replacement in changes:
            with self.subTest(original=original, replacement=replacement):
                self.assert_reject(capture().replace(original, replacement))

    def test_malformed_duplicate_and_missing_records(self):
        text = capture()
        for extra in (SAMPLE, BEACONS, "D75_BB_CFG", "prefix " + SAMPLE,
                      BEACONS + " extra=fixture-secret", "D68C meta bad",
                      "D68C", "D70_IDF_LP_ROUTE", "Guru Meditation"):
            with self.subTest(extra=extra):
                self.assert_reject(text + extra + "\n")
        for changed in (text.replace(SAMPLE + "\n", ""), text.replace(BEACONS + "\n", ""),
                        text.replace(SAMPLE + "\n" + BEACONS, BEACONS + "\n" + SAMPLE)):
            self.assert_reject(changed)


if __name__ == "__main__":
    unittest.main()
