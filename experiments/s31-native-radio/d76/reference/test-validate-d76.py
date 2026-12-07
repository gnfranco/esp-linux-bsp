#!/usr/bin/env python3
"""Exercise the D76 CLI using synthetic UART records only."""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
D75 = runpy.run_path(str(HERE / "test-validate-d75.py"))
PREFIX = "D76_PRE begin_us=63 end_us=67 addr=20109c18"
PRE = (f"{PREFIX} clk_pre=0038e7ff rst_pre=00000000 read=1 pre=1 post=1 "
       "clk_post=0038e7ff rst_post=00000000 words=10003800/10003800")
REFUSAL = f"{PREFIX} clk_pre=00000000 rst_pre=00000000 read=0 pre=0 status=NOT_QUALIFIED"
GUARD = "guard=RF_ACTIVE_CLK_0038e7ff_RST_00000000"
TIMELINE = ("pre_begin_us=63 pre_end_us=67 enable_begin_us=70 first_beacon_us=1000 "
            "live_begin_us=2000 live_end_us=2010 second_beacon_us=390000")


def capture(pre=PRE, live=0x10003802):
    sample = D75["SAMPLE"]
    return D75["capture"]().replace(
        sample, pre + "\n" + sample.replace("00000002/00000002", f"{live:08x}/{live:08x}")
    )


class D76Test(unittest.TestCase):
    def run_capture(self, text):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "uart.log"
            path.write_bytes(text.encode())
            return subprocess.run(
                [sys.executable, "-B", str(HERE / "validate-d76.py"), str(path)],
                capture_output=True, text=True, check=False,
            )

    def assert_report(self, text, *rows):
        result = self.run_capture(text)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout, "\n".join(rows) + "\n")

    def assert_reject(self, text):
        result = self.run_capture(text)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "D76_FAIL invalid or unqualified capture\n")

    def test_comparison(self):
        cases = [
            (0, 2, "0(CLEAR) live=0(CLEAR) change=UNCHANGED",
             "0(CLEAR) live=0(CLEAR) change=UNCHANGED"),
            (0x10003800, 0x10003802, "1(PRESENT) live=1(PRESENT) change=UNCHANGED",
             "7(PRESENT) live=7(PRESENT) change=UNCHANGED"),
            (0x3800, 0x10003802, "0(CLEAR) live=1(PRESENT) change=CHANGED",
             "7(PRESENT) live=7(PRESENT) change=UNCHANGED"),
            (0x10000800, 0x10003802, "1(PRESENT) live=1(PRESENT) change=UNCHANGED",
             "1(PRESENT) live=7(PRESENT) change=CHANGED"),
            (0x10000000, 0x3802, "1(PRESENT) live=0(CLEAR) change=CHANGED",
             "0(CLEAR) live=7(PRESENT) change=CHANGED"),
            (0x3800, 2, "0(CLEAR) live=0(CLEAR) change=UNCHANGED",
             "7(PRESENT) live=0(CLEAR) change=CHANGED"),
        ]
        for pre, live, bit28, bits11_13 in cases:
            with self.subTest(pre=pre, live=live):
                row = PRE.replace("10003800/10003800", f"{pre:08x}/{pre:08x}")
                self.assert_report(
                    capture(row, live).replace("\n", "\r\n"),
                    f"D76_REFERENCE_PASS pre_pair=STABLE live_pair=STABLE {GUARD} {TIMELINE}",
                    f"BIT28 pre={bit28}",
                    f"BITS11_13 pre={bits11_13}",
                )

    def test_pre_guard_refusal(self):
        for clock in ("00000000", "0038e7ff"):
            with self.subTest(clock=clock):
                self.assert_report(
                    capture(REFUSAL.replace("clk_pre=00000000", f"clk_pre={clock}")),
                    "D76_INCONCLUSIVE pre=NOT_QUALIFIED read=0 reason=PRE_GUARD "
                    f"clk_pre={clock} rst_pre=00000000 live_pair=STABLE {GUARD} {TIMELINE}",
                )

    def test_pre_failure(self):
        for old, new in [
            ("10003800/10003800", "10003800/10003000"),
            ("10003800/10003800", "ffffffff/ffffffff"),
            ("10003800/10003800", "10003800/garbage"),
            ("clk_pre=0038e7ff", "clk_pre=0038e7fe"),
            ("rst_pre=00000000", "rst_pre=00000001"),
            ("clk_post=0038e7ff", "clk_post=ffffffff"),
            ("rst_post=00000000", "rst_post=00000001"),
            ("post=1", "post=0"),
            ("read=1 pre=1", "read=0 pre=0"),
            ("begin_us=63", "begin_us=59"),
            ("begin_us=63", "begin_us=68"),
            ("end_us=67", "end_us=70"),
            ("end_us=67", "end_us=71"),
        ]:
            with self.subTest(old=old, new=new):
                self.assert_reject(capture(PRE.replace(old, new)))

    def test_live_and_inherited_failures(self):
        for old, new in [
            ("10003802/10003802", "10003802/10003002"),
            ("10003802/10003802", "ffffffff/ffffffff"),
            ("after=1", "after=2"),
            ("before=1 after=1", "before=0 after=1"),
            ("begin_us=2000", "begin_us=1000"),
            ("begin_us=2000", "begin_us=999"),
            ("end_us=2010", "end_us=390000"),
            ("second=390000 third=0", "second=2010 third=0"),
            ("end_us=2010", "end_us=3001"),
            ("raw=00000001", "raw=00000000"),
            ("timing_ok=1", "timing_ok=0"),
        ]:
            with self.subTest(old=old, new=new):
                self.assert_reject(capture().replace(old, new))
        self.assert_reject(capture(REFUSAL).replace("after=1", "after=2"))

    def test_pre_duration_and_gap_limits(self):
        # Move the first two beacons and all window timestamps far enough
        # forward that either pre-enable limit can fail on its own.
        text = capture().replace("enable_begin_us=70", "enable_begin_us=4070")
        for old, new in [
            ("begin_us=80 end_us=90", "begin_us=4080 end_us=4090"),
            ("window_begin_us=100", "window_begin_us=4100"),
            ("400100", "404100"),
            ("400110", "404110"),
            ("400120", "404120"),
            ("400130", "404130"),
            ("first=1000", "first=5000"),
            ("first_beacon_us=1000", "first_beacon_us=5000"),
            ("begin_us=2000 end_us=2010", "begin_us=6000 end_us=6010"),
        ]:
            text = text.replace(old, new)
        valid = text.replace("begin_us=63 end_us=67", "begin_us=3050 end_us=4050")
        self.assertEqual(self.run_capture(valid).returncode, 0)
        for begin, end in [(3049, 4050), (3049, 3069)]:
            with self.subTest(begin=begin, end=end):
                self.assert_reject(text.replace("begin_us=63 end_us=67",
                                                f"begin_us={begin} end_us={end}"))

    def test_missing_duplicate_malformed_and_reordered(self):
        text = capture()
        for bad in (
            D75["capture"](), text + PRE + "\n", text + "D76_UNKNOWN\n",
            text.replace(PRE, "prefix " + PRE), capture(REFUSAL + " words=00000000/00000000"),
            text.replace(PRE, PRE + " "), text.replace(PRE, "D76_PRE"),
            text.replace("D68C window", "\rD68C window"),
            text.replace(PRE + "\n", "") + PRE + "\n",
            text + D75["BEACONS"] + "\n",
        ):
            with self.subTest(bad=bad):
                self.assert_reject(bad)


if __name__ == "__main__":
    unittest.main()
