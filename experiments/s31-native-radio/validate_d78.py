#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate a paired D78 observation and its D75 terminal rollback."""
import argparse
from pathlib import Path
import re

import validate_d75 as d75

TAG = "S31_D78_BRX "
TERMINAL_TAG = "S31_MAC_CLOCK_RESET_REQUIRED "
TERMINAL = re.compile(TERMINAL_TAG + r"generation=([0-9]+) outcome=observed "
                      r"attempted=2 verified=2 restored=0 cac_changed=1")
RECORD = re.compile(
    TAG + d75.IDENTITY + r"phase=POST_WINDOW addr=20104314 mask=000003ff"
    + r" mpdu_begin=" + d75.NS + r" mpdu_end=" + d75.NS
    + r" brx_begin=" + d75.NS + r" brx_end=" + d75.NS + r" cutoff=" + d75.NS
    + r" mpdu_read=1 brx_read=1 valid=1 word=([0-9a-f]{8}) low10=([0-9a-f]{3})"
    + r" pre_guard=1 post_guard=1 mpdu_map=ok brx_map=ok reason=ok"
)


def require(ok, message):
    if not ok:
        raise RuntimeError("D78 " + message)


def validate(log, base, *, capacity_1700=False, active_ctrl="8005b000"):
    log = "\n".join(line for line in log.splitlines() if not d75.MMC_LATENCY.fullmatch(line))
    require(log.count("S31_D78_") == 1, "unexpected or missing record")
    index, brx = d75.one(log, TAG, RECORD)
    mpdu_index, mpdu = d75.one(log, d75.MPDU_TAG, d75.MPDU)
    _, bb = d75.one(log, d75.BB_TAG, d75.BB)
    terminal_index, terminal = d75.one(log, TERMINAL_TAG, TERMINAL)
    require(terminal_index > index and terminal[1] == brx[1], "terminal reset identity or order")
    require(index == mpdu_index + 1 and brx[1] == mpdu[1], "observer placement or identity")
    rows = log.splitlines()
    d75.validate("\n".join(rows[:index] + rows[index + 1:]), base, capacity_1700=capacity_1700, active_ctrl=active_ctrl)
    require(mpdu[6] == "1", "invalid MPDU")
    mb, me, bbeg, bend, cutoff = map(int, brx.group(2, 3, 4, 5, 6))
    require(int(mpdu[2]) <= int(bb[3]) <= mb <= me <= bbeg <= bend <= int(bb[5])
            <= int(mpdu[3]) < cutoff == int(mpdu[4]), "paired load chronology")
    word, low = (int(value, 16) for value in brx.group(7, 8))
    require(word != 0xffffffff and word & 0x3ff == low, "invalid BRX word or low10")
    return low


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--base", type=lambda val: int(val, 0), required=True)
    args = parser.parse_args()
    try:
        low = validate(args.native.read_text(), args.base)
        outcome = "DIAGNOSTIC_PASS" if 0 < low < 0x3ff else "INCONCLUSIVE"
        print(f"D78_BRX_{outcome} low10={low} RX=UNVALIDATED")
    except (OSError, RuntimeError, ValueError, IndexError, TypeError) as err:
        parser.exit(1, f"{err}\n")
