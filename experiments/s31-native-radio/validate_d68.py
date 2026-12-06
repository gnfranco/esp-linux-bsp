#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate a complete D68-A capture against the D67 window evidence."""
import re

from validate_d65 import validate as validate_d67

TAG = "S31_RX_PHY_SNAPSHOT "
PHASES = ("PRE", "POST_RX", "POST_WINDOW")
RECORD = re.compile(
    TAG + r"v=1 generation=([1-9][0-9]*) attempt=1 phase=(PRE|POST_RX|POST_WINDOW)"
    r" ns=([1-9][0-9]*) valid=1ffff reason=ok lock=LOCK_UNKNOWN"
    r" raw=([0-9a-f]{8}(?:/[0-9a-f]{8}){16})"
)


def validate(log, base):
    summary = validate_d67(log, base, sniffer=True)
    records = [(i, RECORD.fullmatch(line[line.index(TAG):]))
               for i, line in enumerate(log.splitlines()) if TAG in line]
    if len(records) != len(PHASES) or any(row is None for _, row in records):
        raise RuntimeError("D68 missing or invalid snapshot records")
    if tuple(row[2] for _, row in records) != PHASES:
        raise RuntimeError("D68 phase order")

    reset = re.search(r"S31_MAC_CLOCK_RESET_REQUIRED generation=([0-9]+) ", log)
    generations = {row[1] for _, row in records}
    if reset is None or generations != {reset[1]}:
        raise RuntimeError("D68 lease generation")
    lines = log.splitlines()
    summary_index = next(i for i, line in enumerate(lines) if summary in line)
    reset_index = next(i for i, line in enumerate(lines) if reset[0] in line)
    if not summary_index < records[0][0] <= records[-1][0] < reset_index:
        raise RuntimeError("D68 deferred record placement")

    pre, post_rx, post_window = (int(row[3]) for _, row in records)
    elapsed_us = int(re.search(r" elapsed_us=([0-9]+)", summary)[1])
    if not pre < post_rx or not 200_000_000 <= post_window - post_rx <= elapsed_us * 1000 + 999:
        raise RuntimeError("D68 monotonic window timestamps")
    for _, row in records:
        raw = [int(word, 16) for word in row[4].split("/")]
        if any(word == 0xffffffff for i, word in enumerate(raw) if i not in (3, 4)) or not raw[10] & 4:
            raise RuntimeError("D68 invalid raw word or ANA clock gate")
    return summary
