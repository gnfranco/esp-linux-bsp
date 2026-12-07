#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the optional D74 native MAC statistic observation."""
import argparse
from pathlib import Path
import re

from validate_d70 import records
from validate_d71 import IDENTITY, NS, PAIR, PAIR_TAG, RECORD as PHY, RESULT, RESULT_TAG
from validate_d71 import SNAPSHOT_TAG
from validate_d73 import MMC_LATENCY, validate as validate_d73

TAG = "S31_D74_MPDU"
RECORD = re.compile(
    TAG + " " + IDENTITY + r"phase=(POST_RX|POST_WINDOW) addr=2010430c"
    + r" begin=" + NS + r" end=" + NS + r" cutoff=" + NS
    + r" attempted=1 read=1 valid=1 word=([0-9a-f]{8}) low16=([0-9a-f]{4})"
    + r" local_ns=" + NS + r" session_ms=" + NS + r" pre_guard=1 post_guard=1 reason=ok"
)
SAMPLE_MS = 125
INVERSE_MS = 1000
POST_RX_MS = 750
HOLD_MS = 201


def require(ok, message):
    if not ok:
        raise RuntimeError(f"D74 {message}")


def validate(log, base):
    validate_d73(log, base)
    log = "\n".join(line for line in log.splitlines() if not MMC_LATENCY.fullmatch(line))
    observations = records(log, TAG, RECORD)
    require(log.count("S31_D74_") == len(observations) == 2 and all(row for _, row in observations),
            "missing, extra or malformed observer record")
    _, result = records(log, RESULT_TAG, RESULT)[0]
    active = records(log, PAIR_TAG, PAIR)[-2:]
    post_window = int(records(log, SNAPSHOT_TAG, PHY)[2][1][3])
    start, disabled = map(int, result.group(3, 4))
    previous_end = start
    deadline = None
    values = []
    for (index, row), (snapshot_index, snapshot), phase, reserve_ms in zip(
            observations, active, ("POST_RX", "POST_WINDOW"),
            (INVERSE_MS + POST_RX_MS + HOLD_MS + 2 * SAMPLE_MS, INVERSE_MS + SAMPLE_MS)):
        require(row.group(1, 2) == (result[1], phase), "observer identity or phase")
        require(index == active[-1][0] + (1 if phase == "POST_RX" else 2),
                "observer record placement")
        begin, end, cutoff = map(int, row.group(3, 4, 5))
        require(snapshot_index < index and start < begin and int(snapshot[5]) <= begin
                and previous_end < begin < end < disabled
                and (phase != "POST_RX" or end < post_window),
                "observer, snapshot or RX chronology")
        local_ns, session_ms = map(int, row.group(8, 9))
        require(cutoff - begin == SAMPLE_MS * 1_000_000 and end < cutoff
                and local_ns > reserve_ms * 1_000_000 and session_ms > reserve_ms,
                "observer cutoff or reserve")
        require(begin + local_ns <= start + 4_000_000_000
                and (deadline is None or begin + local_ns == deadline), "local deadline")
        deadline = begin + local_ns
        word, low16 = (int(value, 16) for value in row.group(6, 7))
        require(word != 0xffffffff and word & 0xffff == low16, "observer word")
        values.append(low16)
        previous_end = end

    early, late = values
    if 0xffff in values:
        motion = "CEILING"
    elif late > early:
        motion = "RISING"
    elif late == early:
        motion = "FLAT"
    else:
        motion = "FALL_OR_WRAP"
    return motion, early, late


def report(result):
    motion, early, late = result
    interpretation = "MAC_STAT_ACTIVITY" if motion == "RISING" else "INCONCLUSIVE"
    print(f"D74_MPDU_OBSERVER_DIAGNOSTIC_PASS MAC_STAT={motion} "
          f"early={early} late={late} interpretation={interpretation}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--base", type=lambda value: int(value, 0), required=True)
    args = parser.parse_args()
    try:
        report(validate(args.native.read_text(), args.base))
    except (OSError, RuntimeError, ValueError, IndexError) as err:
        parser.exit(1, f"{err}\n")


if __name__ == "__main__":
    main()
