"""Synthetic framing tests for partial range evidence."""

import unittest

from inspect_anchor import inspect
from test_validate_trace import BEGIN, FIRST, LAST, OFF, ON, SYMBOLS, capture, packet, support, sync
from validate_trace import capture_bytes, validate

ANCHOR = bytes(14)


class AnchorTests(unittest.TestCase):
    def test_boundary_and_opaque_suffix(self):
        suffix = packet(2, 2, 5) + support(3, 0x45f) + bytes(8)
        data = ANCHOR + support(0) + sync(1) + suffix
        raw = capture_bytes(capture(data), *SYMBOLS)
        qualified, lines = inspect(raw, *SYMBOLS)
        self.assertTrue(qualified)
        self.assertIn(f"SYNC offset=19 index=1 pc={FIRST:08x}", lines)
        self.assertEqual(lines[-1], f"UNINSPECTED_SUFFIX n={len(suffix)}")
        with self.assertRaises(ValueError):
            validate(capture(data), *SYMBOLS)

    def test_direct_and_enable_support(self):
        for stream in (sync(), support(0, 0x41f) + sync(1)):
            with self.subTest(stream=stream):
                self.assertTrue(inspect(ANCHOR + stream, *SYMBOLS)[0])

    def test_later_in_range_is_partial(self):
        for pc in (FIRST + 4, LAST):
            qualified, lines = inspect(ANCHOR + sync(pc=pc), *SYMBOLS)
            self.assertFalse(qualified)
            self.assertIn(f"SUPPORTED_IN_RANGE_PC pc={pc:08x}", lines)

    def test_never_skip_an_earlier_sync(self):
        for pc in (ON, BEGIN, BEGIN + 4, FIRST + 2, OFF):
            with self.subTest(pc=pc):
                qualified, lines = inspect(ANCHOR + sync(pc=pc) + sync(1), *SYMBOLS)
                self.assertFalse(qualified)
                self.assertEqual(lines[-1], "SYNC_OUTSIDE_LINKED_RANGE")

    def test_never_scan_for_later_boundary_or_skip_packets(self):
        for stream in (
            bytes(13) + sync(),
            b"x" + ANCHOR + sync(),
            ANCHOR + b"\x01" + sync(),
            ANCHOR + sync(1),
            ANCHOR + support(0) + sync(2),
            ANCHOR + support(0, 0x48f) + sync(1),
            ANCHOR + support(0, 0x45f) + sync(1),
            ANCHOR + support(0) + support(1) + sync(2),
            ANCHOR + support(0, 0x00f) + sync(1),
            ANCHOR + packet(0, 2, 5) + sync(1),
            ANCHOR + sync(extra=1 << 38) + sync(1),
            ANCHOR + bytes([0x28]) + sync()[1:] + sync(1),
            ANCHOR + sync()[:-1],
            ANCHOR + support(0) + bytes(13),
        ):
            with self.subTest(stream=stream):
                qualified, lines = inspect(stream, *SYMBOLS)
                self.assertFalse(qualified)
                self.assertFalse(any(line.startswith("SUPPORTED_IN_RANGE_PC") for line in lines))
