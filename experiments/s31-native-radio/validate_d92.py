#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""D92 exact guarded format edges plus the unchanged D90-C contract."""
import argparse
from pathlib import Path
import re
import validate_d90c as d90c

EXPECTED = [
    "S31_D92_FORMAT_STORE phase=set addr=20104098 from=00280100 to=00280101",
    "S31_D92_FORMAT_VERIFIED phase=set addr=20104098 pair=00280101/00280101",
    "S31_D92_FORMAT_STORE phase=restore addr=20104098 from=00280101 to=00280100",
    "S31_D92_FORMAT_VERIFIED phase=restore addr=20104098 pair=00280100/00280100",
    "S31_D92_FORMAT_RESULT set=1/1 restore=1/1 expected=00280100",
]

def validate(log, base, *, active_ctrl="8005b000"):
    result = d90c.validate(log, base, active_ctrl=active_ctrl)
    lines = log.splitlines()
    def positions(token):
        return [(i, line[line.index(token):].strip()) for i, line in enumerate(lines) if token in line]
    records = positions("S31_D92_FORMAT_")
    if [row for _, row in records] != EXPECTED:
        raise RuntimeError("D92 exact edge/result records absent, duplicate or wrong")
    def unique(token):
        found = positions(token)
        if len(found) != 1:
            raise RuntimeError("D92 prerequisite record count: "+token)
        return found[0][0]
    active = unique("S31_MAC_RX_WINDOW_ACTIVE ")
    release = unique("S31_MAC_RX_RELEASE_VERIFIED edge=release ")
    enable = unique("S31_MAC_RX_WINDOW_STORE attempt=1 ")
    disable = unique("S31_MAC_RX_WINDOW_STORE attempt=2 ")
    restore = unique("S31_MAC_RX_RELEASE_VERIFIED edge=restore ")
    summary = unique("S31_MAC_RX_WINDOW outcome=observed ")
    a,b,c,d,e = [i for i,_ in records]
    if not active < a < b < release < enable < disable < restore < c < d < e < summary:
        raise RuntimeError("D92 wrong format edge order or FE/RX inverse")
    return result

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native",type=Path,required=True)
    p.add_argument("--base",type=lambda s:int(s,0),required=True)
    args=p.parse_args()
    try:
        low,_=validate(args.native.read_text(),args.base)
    except (OSError,RuntimeError) as err:
        p.exit(1,f"{err}\n")
    print(f"S31_D92_FORMAT_LOW_RECORDS_VALID brx_low10={low:03x}")
