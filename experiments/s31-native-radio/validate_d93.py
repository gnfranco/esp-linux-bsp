#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the D93 beacon reload window and its D90-C rollback contract."""
import argparse
from pathlib import Path

import validate_d90c as d90c


def validate(log, base):
    if "S31_D92_FORMAT_" in log:
        raise RuntimeError("D93 mixed D92 format profile")
    return d90c.validate(log, base, active_ctrl="8805b000")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--base", type=lambda val: int(val, 0), required=True)
    args = parser.parse_args()
    try:
        low, _ = validate(args.native.read_text(), args.base)
    except (OSError, RuntimeError) as err:
        parser.exit(1, f"{err}\n")
    print(f"S31_D93_BEACON_RELOAD_RECORDS_VALID brx_low10={low:03x}")
