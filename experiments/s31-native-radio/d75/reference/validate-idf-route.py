#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the additional D70-A LP-route word with a proven D68-C receiver."""
import re
import runpy
import sys
from pathlib import Path

PHASES = ("PRE", "POST_RX", "POST_WINDOW")
TAG = "D70_IDF_LP_ROUTE"
ROUTE = re.compile(TAG + r" phase=(PRE|POST_RX|POST_WINDOW) addr=2010f00c"
                   r" begin_us=(\d+) end_us=(\d+) valid=1 raw=([a-f0-9]{8})")


def validate(text, reference_path):
    base = runpy.run_path(str(reference_path))
    result = base["validate"](text)
    text = text.replace("\r", "")
    snapshots = base["SNAP"].findall(text)
    records = [ROUTE.fullmatch(line) for line in text.splitlines() if TAG in line]
    if text.count(TAG) != 3 or len(records) != 3 or any(row is None for row in records):
        raise ValueError("D70 reference route records")
    if tuple(row[1] for row in records) != PHASES:
        raise ValueError("D70 reference phase order")
    values = []
    for row, snap in zip(records, snapshots):
        if row.group(1, 2, 3) != snap[:3]:
            raise ValueError("D70 reference snapshot timeline")
        value = int(row[4], 16)
        if value == 0xffffffff or int(snap[6].split("/")[10], 16) != 7:
            raise ValueError("D70 reference route/gates")
        values.append(value)
    print("D70_IDF_ROUTE_PASS " + "/".join(f"{word:08x}" for word in values))
    return result, values


if __name__ == "__main__":
    try:
        validate(Path(sys.argv[1]).read_text(errors="replace"),
                 Path(__file__).with_name("validate-reference.py"))
    except (ValueError, IndexError) as err:
        print("D70_IDF_ROUTE_FAIL", err)
        sys.exit(1)
