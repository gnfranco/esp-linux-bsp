#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate D88 tail records in one successful RX window transcript."""
import argparse
from pathlib import Path
import re

TAG = "S31_D88_TAIL "
RECORD = re.compile(TAG + r"index=([0-3]) before=([0-9]{1,4}) a=([0-9]{1,4})"
                    r" b=([0-9]{1,4}) classification=(zero-baseline|observed-nonzero|inconclusive)")
SUMMARY = "S31_MAC_RX_WINDOW outcome="
LAST_PREFIX = "S31_MAC_RX_WINDOW_BYTES index=3 offset=96 "


def validate(log):
    """Return per-buffer counts in before, after A, after B order."""
    rows = log.splitlines()
    prefix = [i for i, row in enumerate(rows) if LAST_PREFIX in row]
    summaries = [i for i, row in enumerate(rows) if SUMMARY in row]
    positions = [i for i, row in enumerate(rows) if TAG.rstrip() in row]
    if (len(prefix) != 1 or len(summaries) != 1 or len(positions) != 4
            or not prefix[0] < positions[0] <= positions[-1] < summaries[0]):
        raise RuntimeError("D88 tail record count or order")
    summary = rows[summaries[0]]
    if (SUMMARY + "observed stage=complete " not in summary
            or " disabled_verified=1 analog_restored=1 " not in summary):
        raise RuntimeError("D88 requires a successful restored window")

    counts = []
    for index, position in enumerate(positions):
        row = rows[position]
        match = RECORD.fullmatch(row[row.index(TAG.rstrip()):])
        if not match or int(match[1]) != index:
            raise RuntimeError("D88 malformed or out-of-order tail record")
        before, a, b = map(int, match.groups()[1:4])
        classification = "inconclusive"
        if before == 0 and a == b:
            classification = "observed-nonzero" if a else "zero-baseline"
        if max(before, a, b) > 2088 or match[5] != classification:
            raise RuntimeError("D88 invalid tail count or classification")
        counts.append((before, a, b))
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True)
    args = parser.parse_args()
    try:
        validate(args.native.read_text())
    except (OSError, RuntimeError) as err:
        parser.exit(1, f"{err}\n")
    print("S31_D88_TAIL_RECORDS_VALID")
