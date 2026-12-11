#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate a successful D90-C capacity-1700 window transcript."""
import argparse
from pathlib import Path

import validate_d78 as d78
import validate_d88_tail as d88


def validate(log, base, *, active_ctrl="8005b000"):
    low = d78.validate(log, base, capacity_1700=True, active_ctrl=active_ctrl)
    return low, d88.validate(log)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--base", type=lambda val: int(val, 0), required=True)
    args = parser.parse_args()
    try:
        low, _ = validate(args.native.read_text(), args.base)
    except (OSError, RuntimeError) as err:
        parser.exit(1, f"{err}\n")
    print(f"S31_D90C_CAPACITY_1700_RECORDS_VALID brx_low10={low:03x}")
