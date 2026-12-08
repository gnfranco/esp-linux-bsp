"""Host-only mathematical model for caller-supplied synthetic data."""

from collections.abc import Sequence
from dataclasses import dataclass

MAX_ENTRIES = 85
BOUND_SENTINEL = 85
ENCODING_COUNT = 7
CODES_PER_ENCODING = 6
MAX_CODE = ENCODING_COUNT * CODES_PER_ENCODING - 1


@dataclass(frozen=True)
class GainResult:
    entries: tuple[int, ...]
    terminal_index: int


def _validate_integer(name: str, value: int, maximum: int) -> None:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"{name} must be an integer in [0, {maximum}]")


def generate_gain_sequence(
    *,
    segment_widths: Sequence[int],
    segment_starts: Sequence[int],
    rf_codes: Sequence[int],
    encoding_lookup: Sequence[int],
    stop_threshold: int,
    output_capacity: int = MAX_ENTRIES,
) -> GainResult:
    """Return immutable synthetic entries, or raise without exposing partial output."""
    widths, starts, codes, lookup = map(
        tuple, (segment_widths, segment_starts, rf_codes, encoding_lookup)
    )
    if not 1 <= len(widths) == len(starts) == len(codes) <= 256:
        raise ValueError("segment arrays must have the same length in [1, 256]")
    if len(lookup) != ENCODING_COUNT:
        raise ValueError("encoding_lookup must contain seven entries")
    for name, values, maximum in (
        ("segment_widths", widths, 127),
        ("segment_starts", starts, MAX_CODE),
        ("rf_codes", codes, 0xFFFF),
        ("encoding_lookup", lookup, 0xFFFF),
    ):
        for index, value in enumerate(values):
            _validate_integer(f"{name}[{index}]", value, maximum)
    _validate_integer("stop_threshold", stop_threshold, 0xFFFFFFFF)
    _validate_integer("output_capacity", output_capacity, MAX_ENTRIES)

    entries = []
    segment = 0
    last_segment = len(widths) - 1
    code = starts[0]
    for index in range(MAX_ENTRIES):
        if segment < last_segment and code == starts[segment] + widths[segment]:
            segment += 1
            while segment < last_segment and widths[segment] == 0:
                segment += 1
            code = starts[segment]

        _validate_integer("generated code", code, MAX_CODE)
        if index >= output_capacity:
            raise ValueError("synthetic output exceeds output_capacity")
        quotient, remainder = divmod(code, CODES_PER_ENCODING)
        encoded = (lookup[quotient] << 4) & 0xFFFF
        entries.append((codes[segment] << 12) + encoded + remainder)
        if code > stop_threshold:
            return GainResult(tuple(entries), index)
        code += 1

    return GainResult(tuple(entries), BOUND_SENTINEL)
