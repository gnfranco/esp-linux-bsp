import unittest

from model import GainResult, generate_gain_sequence


class GainModelTests(unittest.TestCase):
    def generate(self, **overrides):
        inputs = dict(
            segment_widths=(1, 1),
            segment_starts=(5, 4),
            rf_codes=(1, 2),
            encoding_lookup=(3, 9, 14, 20, 25, 30, 37),
            stop_threshold=6,
        )
        return generate_gain_sequence(**(inputs | overrides))

    def test_single_width_change_changes_entry_sequence_and_index(self):
        # By hand: baseline codes 5 | 4,5,6,7. Width +1 gives 5,6 | 4,5,6,7.
        self.assertEqual(self.generate(), GainResult(
            (0x1035, 0x2034, 0x2035, 0x2090, 0x2091), 4))
        self.assertEqual(self.generate(segment_widths=(2, 1)), GainResult(
            (0x1035, 0x1090, 0x2034, 0x2035, 0x2090, 0x2091), 5))

    def test_minimum_and_strict_threshold(self):
        self.assertEqual(self.generate(
            segment_widths=(0,), segment_starts=(0,), rf_codes=(0,),
            encoding_lookup=(0,) * 7, stop_threshold=0, output_capacity=2,
        ), GainResult((0, 1), 1))

    def test_maximum_code_and_unsigned_halfword_packing(self):
        # q=6, r=5, shifted lookup truncates to 0xfff0 and overlaps the RF term.
        self.assertEqual(self.generate(
            segment_widths=(127,), segment_starts=(41,), rf_codes=(0xFFFF,),
            encoding_lookup=(0,) * 6 + (0xFFFF,), stop_threshold=40,
        ), GainResult((0x1000EFF5,), 0))

    def test_every_quotient_boundary(self):
        for quotient in range(1, 7):
            with self.subTest(quotient=quotient):
                code = quotient * 6
                self.assertEqual(self.generate(
                    segment_widths=(0,), segment_starts=(code - 1,), rf_codes=(0,),
                    encoding_lookup=(0, 1, 2, 3, 4, 5, 6), stop_threshold=code - 1,
                ), GainResult((16 * (quotient - 1) + 5, 16 * quotient), 1))

    def test_skip_zero_width_including_initial_but_keep_final(self):
        self.assertEqual(self.generate(
            segment_widths=(0, 0, 0), segment_starts=(0, 41, 5), rf_codes=(1, 2, 3),
            stop_threshold=5,
        ), GainResult((0x3035, 0x3090), 1))

    def test_transition_happens_before_lookup_validation(self):
        result = self.generate(
            segment_widths=(2, 41, 41, 0), segment_starts=(40, 0, 0, 0),
            rf_codes=(1, 2, 3, 4), stop_threshold=41,
        )
        self.assertEqual(result.entries[:3], (0x1254, 0x1255, 0x2030))
        self.assertEqual(result.terminal_index, 85)

    def test_sentinel_and_stop_on_last_slot(self):
        inputs = dict(segment_widths=(41, 41, 0), rf_codes=(0, 0, 0),
                      encoding_lookup=(0,) * 7, stop_threshold=40)
        prefix = (0, 1, 2, 3, 4, 5) * 6 + (0, 1, 2, 3, 4)
        self.assertEqual(self.generate(**inputs, segment_starts=(0, 0, 38)),
                         GainResult(prefix * 2 + (2, 3, 4), 85))
        self.assertEqual(self.generate(**inputs, segment_starts=(0, 0, 39)),
                         GainResult(prefix * 2 + (3, 4, 5), 84))

    def test_output_capacity_rejection(self):
        for capacity in (0, 4):
            with self.subTest(capacity=capacity), self.assertRaisesRegex(ValueError, "exceeds"):
                self.generate(output_capacity=capacity)
        self.assertEqual(len(self.generate(output_capacity=5).entries), 5)

    def test_reject_out_of_lookup_code(self):
        with self.assertRaisesRegex(ValueError, "generated code"):
            self.generate(segment_widths=(1,), segment_starts=(41,), rf_codes=(0,),
                          stop_threshold=41)

    def test_invalid_shapes(self):
        for overrides in ({'segment_widths': ()}, {'segment_starts': (0,)},
                          {'encoding_lookup': (0,) * 8},
                          dict(segment_starts=(0,) * 257, segment_widths=(0,) * 257,
                               rf_codes=(0,) * 257)):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.generate(**overrides)

    def test_invalid_domains(self):
        for name, value in (
            ("segment_starts", (-1, 0)), ("segment_starts", (42, 0)),
            ("segment_widths", (-1, 0)), ("segment_widths", (128, 0)),
            ("rf_codes", (0, 65536)), ("rf_codes", (-1, 0)),
            ("encoding_lookup", (65536,) * 7), ("encoding_lookup", (-1,) * 7),
            ("stop_threshold", -1), ("stop_threshold", 1 << 32),
            ("stop_threshold", True), ("stop_threshold", 1.0),
            ("output_capacity", -1), ("output_capacity", 86),
        ):
            with self.subTest(name=name, value=value), self.assertRaisesRegex(ValueError, name):
                self.generate(**{name: value})


if __name__ == "__main__":
    unittest.main()
