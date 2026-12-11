#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate combined, separately qualified D92 and D93 RX edges."""
import argparse
from pathlib import Path
from validate_d92 import validate as validate_d92

def validate(log, base):
    return validate_d92(log, base, active_ctrl="8805b000")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native",type=Path,required=True)
    p.add_argument("--base",type=lambda s:int(s,0),required=True)
    args=p.parse_args()
    try:
        low,_=validate(args.native.read_text(),args.base)
    except (OSError,RuntimeError) as err:
        p.exit(1,f"{err}\n")
    print(f"S31_D94_COMBINED_RX_RECORDS_VALID brx_low10={low:03x}")
