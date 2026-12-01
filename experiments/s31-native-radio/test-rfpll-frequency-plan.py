#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline transaction and calibration-edge model for one fixed passive channel."""

from dataclasses import dataclass
from itertools import islice
import unittest


RFPLL = 0x62
SDM = 0x63
MASTER = 1
CAL_DONE = 1 << 1
POLL_LIMIT = 100
POLL_DELAY_US = 20

# (slave, master, selector bit, route bit, required route bit value)
ROUTES = ((SDM, MASTER, 4, 6, 0), (RFPLL, MASTER, 5, 7, 0))


@dataclass(frozen=True)
class MaskedOp:
    slave: int
    master: int
    reg: int
    mask: int
    value: int

    def apply(self, previous):
        return (previous & ~self.mask) | self.value


def sdm_word(channel, *, xtal_mhz, correction):
    for name, value in (("channel", channel), ("xtal_mhz", xtal_mhz),
                        ("correction", correction)):
        if type(value) is not int:
            raise ValueError(f"{name} must be an integer")
    if not 1 <= channel <= 13 or xtal_mhz != 40 or correction != 0:
        raise ValueError("supported inputs are channels 1–13, 40 MHz XTAL and zero correction")
    frequency_mhz = 2407 + 5 * channel
    return (frequency_mhz * (1 << 21)) // 120 - (1 << 24)


def plan(channel, *, xtal_mhz, correction):
    word = sdm_word(channel, xtal_mhz=xtal_mhz, correction=correction)
    return (
        MaskedOp(RFPLL, MASTER, 11, 0x40, 0),
        MaskedOp(RFPLL, MASTER, 2, 0x80, 0x80),
        MaskedOp(RFPLL, MASTER, 2, 0x3f, 0x3f),
        MaskedOp(SDM, MASTER, 0, 0x08, 0),
        MaskedOp(SDM, MASTER, 3, 0xff, word >> 19),
        MaskedOp(SDM, MASTER, 4, 0xff, (word >> 11) & 0xff),
        MaskedOp(SDM, MASTER, 5, 0xff, (word >> 3) & 0xff),
        MaskedOp(SDM, MASTER, 6, 0x07, word & 0x07),
        MaskedOp(SDM, MASTER, 0, 0x08, 0x08),
        MaskedOp(RFPLL, MASTER, 0, 0x40, 0),
        MaskedOp(RFPLL, MASTER, 0, 0x20, 0),
        MaskedOp(RFPLL, MASTER, 0, 0x20, 0x20),
        MaskedOp(RFPLL, MASTER, 0, 0x40, 0x40),
    )


@dataclass(frozen=True)
class CalibrationObservation:
    baseline: int | None
    samples: tuple
    low_poll: int | None
    high_poll: int | None

    @property
    def done_seen(self):
        return any(status is not None and status & CAL_DONE
                   for status in self.samples)

    @property
    def read_fault(self):
        return self.baseline is None or any(s is None for s in self.samples)

    @property
    def timed_out(self):
        return self.high_poll is None

    @property
    def fresh_evidence(self):
        # A failed bus read is never a successful native gate.
        return self.high_poll is not None and not self.read_fault


def observe_calibration(baseline, samples):
    """Use a pre-restart reg7 baseline and post-restart reg7 samples.

    Poll numbers start at 1. None represents an unavailable sample.
    A low baseline can arm the observation. A high or missing baseline
    requires a sampled low before a high can count.
    """
    saw_low = baseline is not None and not (baseline & CAL_DONE)
    low_poll = None
    recorded = []
    for poll, status in enumerate(islice(samples, POLL_LIMIT), 1):
        recorded.append(status)
        if status is None:
            continue
        if not (status & CAL_DONE):
            if low_poll is None:
                low_poll = poll
            saw_low = True
        elif saw_low:
            return CalibrationObservation(baseline, tuple(recorded), low_poll, poll)
    return CalibrationObservation(baseline, tuple(recorded), low_poll, None)


class FrequencyPreflightTests(unittest.TestCase):
    def test_all_channels_and_byte_roundtrip(self):
        expected_words = (
            0x1833333, 0x1848888, 0x185dddd, 0x1873333, 0x1888888,
            0x189dddd, 0x18b3333, 0x18c8888, 0x18ddddd, 0x18f3333,
            0x1908888, 0x191dddd, 0x1933333,
        )
        for channel, expected in enumerate(expected_words, 1):
            with self.subTest(channel=channel):
                self.assertEqual(sdm_word(channel, xtal_mhz=40, correction=0), expected)
                high, middle, low, tail = (
                    op.value for op in plan(channel, xtal_mhz=40, correction=0)[4:8]
                )
                packed = int.from_bytes(bytes((high, middle, low)), "big")
                self.assertEqual((packed << 3) | tail, expected)

    def test_invalid_requests(self):
        for field, invalid_values in (
            ("channel", (-1, 0, 14, 256, True, False, 6.0, "6", None)),
            ("xtal_mhz", (26, 39, 41, True, 40.0, "40", None)),
            ("correction", (-1, 1, True, False, 0.0, "0", None)),
        ):
            for invalid in invalid_values:
                with self.subTest(field=field, value=invalid):
                    request = dict(channel=6, xtal_mhz=40, correction=0)
                    request[field] = invalid
                    with self.assertRaises(ValueError):
                        plan(**request)

    def test_order_and_route_audit(self):
        expected = (
            (0x62, 1, 11, 0x40, 0x00),
            (0x62, 1, 2, 0x80, 0x80),
            (0x62, 1, 2, 0x3f, 0x3f),
            (0x63, 1, 0, 0x08, 0x00),
            (0x63, 1, 3, 0xff, 0x31),
            (0x63, 1, 4, 0xff, 0x3b),
            (0x63, 1, 5, 0xff, 0xbb),
            (0x63, 1, 6, 0x07, 0x05),
            (0x63, 1, 0, 0x08, 0x08),
            (0x62, 1, 0, 0x40, 0x00),
            (0x62, 1, 0, 0x20, 0x00),
            (0x62, 1, 0, 0x20, 0x20),
            (0x62, 1, 0, 0x40, 0x40),
        )
        operations = plan(6, xtal_mhz=40, correction=0)
        self.assertEqual(operations, tuple(MaskedOp(*entry) for entry in expected))
        self.assertEqual(ROUTES, ((0x63, 1, 4, 6, 0), (0x62, 1, 5, 7, 0)))

    def test_preserves_untouched_bits(self):
        for op in plan(6, xtal_mhz=40, correction=0):
            for previous in range(256):
                updated = op.apply(previous)
                self.assertEqual((updated ^ previous) & ~op.mask, 0)
                self.assertEqual(updated & op.mask, op.value)

    def test_baseline_high_requires_fresh_edge(self):
        self.assertEqual(
            observe_calibration(0x82, (0x82, None, 0x80, 0x82, 0x80)),
            CalibrationObservation(0x82, (0x82, None, 0x80, 0x82), 3, 4),
        )
        stale = observe_calibration(0x82, [0x82] * 100)
        self.assertTrue(stale.timed_out)
        self.assertTrue(stale.done_seen)
        self.assertFalse(stale.fresh_evidence)
        self.assertFalse(observe_calibration(0x82, (0, None, 2)).fresh_evidence)
        self.assertTrue(observe_calibration(0x82, (0, 2)).fresh_evidence)

    def test_baseline_low_arms_first_high(self):
        self.assertEqual(
            observe_calibration(0x04, (0x06,)),
            CalibrationObservation(0x04, (0x06,), None, 1),
        )

    def test_missing_baseline_requires_sampled_low(self):
        self.assertTrue(observe_calibration(None, (None, 2)).timed_out)
        missing = observe_calibration(None, (2, 0, 2))
        self.assertEqual(missing.high_poll, 3)
        self.assertTrue(missing.read_fault)
        self.assertFalse(missing.fresh_evidence)

    def test_timeout_and_poll_limit(self):
        self.assertTrue(observe_calibration(0, ()).timed_out)
        self.assertTrue(observe_calibration(0, [None] * 100).timed_out)
        self.assertTrue(observe_calibration(0, [4] * 100).timed_out)
        self.assertEqual(observe_calibration(0, [0] * 99 + [2]).high_poll, 100)
        result = observe_calibration(0, [0] * 100 + [2])
        self.assertTrue(result.timed_out)
        self.assertEqual(len(result.samples), 100)
        self.assertEqual(POLL_DELAY_US, 20)


if __name__ == "__main__":
    unittest.main()
