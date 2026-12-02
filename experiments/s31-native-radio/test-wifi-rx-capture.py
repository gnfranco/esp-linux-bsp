#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Synthetic, offline regression for the S31 capture decoder."""
import importlib.util
import struct
import unittest
import zlib
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "capture", Path(__file__).with_name("decode-wifi-rx-capture.py"))
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)
BASE = 0x2f034000


def beacon(ssid=b"S31-LAB", channel=6):
    header = (b"\x80\x00\x00\x00" + b"\xff" * 6 +
              b"\x02\x11\x22\x33\x44\x55" * 2 + b"\x30\x12")
    fixed = struct.pack("<QHH", 1234567, 100, 1)
    return header + fixed + bytes((0, len(ssid))) + ssid + bytes((3, 1, channel))


def make_blob(frame=None, offset=0, fcs=True, index=0):
    data = bytearray(capture.TOTAL)
    for i in range(capture.COUNT):
        struct.pack_into("<III", data, i * 12, 0x822a08a8,
                         BASE + 48 + i * 2216,
                         BASE + (i + 1) * 12 if i < 3 else 0)
    if frame is not None:
        record = b"\xa5" * offset + frame
        if fcs:
            record += struct.pack("<I", zlib.crc32(frame))
        struct.pack_into("<I", data, index * 12, (len(record) << 14) | 2216)
        start = 48 + index * 2216
        data[start:start + len(record)] = record
    return bytes(data)


def inspect(data, **kwargs):
    return capture.inspect_capture(data, data, base=BASE, **kwargs)


class CaptureTests(unittest.TestCase):
    def test_initial_chain(self):
        result = inspect(make_blob())
        self.assertTrue(all(x["state"] == "hardware-owned"
                            for x in result["descriptors"]))
        self.assertFalse(result["rf_reception_proven"])
        self.assertFalse(result["hardware_completion_proven"])

    def test_beacon_with_crc(self):
        row = inspect(make_blob(beacon(), offset=28), frame_offset=28,
                      fcs="present")["descriptors"][0]
        self.assertEqual(row["state"], "owner-clear-candidate")
        self.assertEqual(row["beacon"]["ssid"], "S31-LAB")
        self.assertEqual(row["beacon"]["channel_ds"], 6)
        self.assertEqual(row["beacon"]["classification"], "fcs-valid-candidate")
        self.assertEqual(row["beacon"]["sequence"], 0x123)

    def test_last_descriptor_no_fcs(self):
        result = inspect(make_blob(beacon(b""), fcs=False, index=3),
                         frame_offset=0, fcs="absent")
        self.assertEqual(result["descriptors"][3]["beacon"]["ssid_hex"], "")
        self.assertEqual(result["descriptors"][3]["beacon"]["classification"],
                         "structural-candidate-no-fcs")
        self.assertEqual(result["descriptors"][3]["next"], "0x00000000")

    def test_no_layout_no_decoding(self):
        row = inspect(make_blob(beacon()))["descriptors"][0]
        self.assertNotIn("beacon", row)

    def test_bad_crc(self):
        data = bytearray(make_blob(beacon()))
        data[48 + 25] ^= 1
        self.assertEqual(inspect(bytes(data), frame_offset=0, fcs="present")
                         ["descriptors"][0]["frame_rejected"], "FCS mismatch")

    def test_mismatch_and_truncation(self):
        data = make_blob(beacon())
        with self.assertRaisesRegex(ValueError, "differ"):
            capture.inspect_capture(data, make_blob(), base=BASE)
        with self.assertRaisesRegex(ValueError, "exactly"):
            inspect(data[:-1])
        with self.assertRaisesRegex(ValueError, "exactly"):
            inspect(data + b"x")

    def test_bad_base(self):
        data = make_blob()
        for base in (BASE + 1, 0x50000000, capture.POOL_END - 4,
                     capture.POOL_START - 4):
            with self.subTest(base=base), self.assertRaises(ValueError):
                capture.inspect_capture(data, data, base=base)

    def test_bad_geometry(self):
        for offset, word in ((4, 0x50000000), (8, BASE), (0, 0x822a08a4)):
            data = bytearray(make_blob(beacon()))
            struct.pack_into("<I", data, offset, word)
            with self.subTest(offset=offset):
                self.assertEqual(inspect(bytes(data))["descriptors"][0]["state"],
                                 "invalid-geometry")

    def test_bad_length(self):
        data = bytearray(make_blob())
        struct.pack_into("<I", data, 0, (2217 << 14) | 2216)
        self.assertEqual(inspect(bytes(data))["descriptors"][0]["state"],
                         "invalid-length")

    def test_empty_owner_clear(self):
        data = bytearray(make_blob())
        struct.pack_into("<I", data, 0, 2216)
        self.assertEqual(inspect(bytes(data))["descriptors"][0]["state"],
                         "empty-owner-clear")

    def test_layout_required(self):
        data = make_blob(beacon())
        for args in ({"frame_offset": 0}, {"fcs": "present"},
                     {"frame_offset": -1, "fcs": "present"},
                     {"frame_offset": 0, "fcs": "guess"}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                inspect(data, **args)

    def test_bad_offset(self):
        row = inspect(make_blob(beacon()), frame_offset=999,
                      fcs="present")["descriptors"][0]
        self.assertEqual(row["frame_rejected"], "frame offset outside descriptor length")

    def test_malformed_beacons(self):
        original = beacon()
        cases = [
            (b"\x40" + original[1:], "not a conventional beacon"),
            (original[:1] + b"\x40" + original[2:], "not a conventional beacon"),
            (original[:4] + b"\x02" + original[5:], "beacon destination not broadcast"),
            (original[:10] + b"\x01" + original[11:], "invalid transmitter/BSSID"),
            (original[:22] + b"\x31" + original[23:], "fragmented beacon"),
            (original[:32] + b"\x00\x00" + original[34:], "zero beacon interval"),
            (original[:35], "truncated beacon"),
            (original + b"\x01", "truncated information element header"),
            (original + b"\x01\x02\x00", "truncated information element body"),
            (original + b"\x00\x00", "invalid or duplicate SSID"),
            (beacon(b"x" * 33), "invalid or duplicate SSID"),
            (beacon(channel=0), "invalid or duplicate DS channel"),
            (original + b"\x03\x01\x06", "invalid or duplicate DS channel"),
            (original[:36], "missing SSID element"),
        ]
        for frame, error in cases:
            with self.subTest(error=error):
                row = inspect(make_blob(frame, fcs=False), frame_offset=0,
                              fcs="absent")["descriptors"][0]
                self.assertEqual(row["frame_rejected"], error)


if __name__ == "__main__":
    unittest.main(verbosity=2)
