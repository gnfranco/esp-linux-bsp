#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate a single D71 native WIFIPWR selector trial."""
import argparse
from pathlib import Path
import re
import struct

from validate_d68 import RECORD, TAG as SNAPSHOT_TAG
from validate_d70 import PHASES, records
from validate_d70b2 import RECORD as TIMG, TAG as TIMG_TAG, _validate as validate_timg

PAIR_TAG = "S31_D71_PAIR "
EDGE_TAG = "S31_D71_EDGE "
RESULT_TAG = "S31_D71_RESULT "
IDENTITY = r"v=1 generation=([1-9][0-9]*) attempt=1 "
NS = r"([1-9][0-9]*)"
PAIR = re.compile(
    PAIR_TAG + IDENTITY + r"phase=(PRE|POST_RX|POST_WINDOW|SET|RESTORE)"
    + r" side=(sample|before|after) begin=" + NS + r" end=" + NS
    + r" reads=2 valid=1 raw_le=([0-9a-f]{72})/([0-9a-f]{72})"
)
EDGE = re.compile(
    EDGE_TAG + IDENTITY + r"phase=(SET|RESTORE) addr=2010f00c"
    + r" begin=" + NS + r" store=" + NS + r" end=" + NS + r" attempted=1 verified=1"
)
RESULT = re.compile(
    RESULT_TAG + IDENTITY + r"outcome=verified fe_released=" + NS
    + r" rx_start=" + NS + r" disabled=" + NS + r" fe_inverse=" + NS
)


def require(ok, message):
    if not ok:
        raise RuntimeError(f"D71 {message}")


def validate(log, base):
    return _validate(log, base, expected_gates=(4, 4, 4))


def _validate(log, base, *, expected_gates):
    _, counts = validate_timg(log, base, expected_routes=(0, 1, 1), expected_gates=expected_gates)
    require(len(set(counts["PRE"])) > 1, "requires movement within PRE")

    edges = records(log, EDGE_TAG, EDGE)
    pairs = records(log, PAIR_TAG, PAIR)
    results = records(log, RESULT_TAG, RESULT)
    timg = records(log, TIMG_TAG, TIMG)
    snapshots = records(log, SNAPSHOT_TAG, RECORD)
    require(len(edges) == 2 and len(pairs) == 7 and len(results) == 1
            and all(row for _, row in edges + pairs + results), "missing or malformed evidence")
    (set_index, set_edge), (restore_index, restore_edge) = edges
    result_index, result = results[0]
    generation = snapshots[0][1][1]
    require(all(row[1] == generation for _, row in edges + pairs + results), "lease identity")
    require((set_edge[2], restore_edge[2]) == ("SET", "RESTORE"), "edge order")
    require([index for index, _ in pairs] ==
            [set_index + 1, set_index + 2, restore_index + 1, restore_index + 2]
            + [index + 1 for index, _ in timg], "paired record placement")
    require(set_index + 3 == restore_index and restore_index + 3 == result_index
            and result_index < snapshots[0][0], "edge record placement")

    force = None
    intervals = []
    for (_, row), (phase, side, route, gate) in zip(pairs, (
            ("SET", "before", 0, 4), ("SET", "after", 1, 4),
            ("RESTORE", "before", 1, 4), ("RESTORE", "after", 0, 4),
            *((phase, "sample", route, gate)
              for phase, route, gate in zip(PHASES, (0, 1, 1), expected_gates)))):
        require(row.group(2, 3) == (phase, side), "paired record identity")
        require(row[6] == row[7], "unstable paired words")
        words = struct.unpack("<9I", bytes.fromhex(row[6]))
        if force is None:
            force = words[2]
        ctrl = 0x8005b000 if phase in PHASES[1:] else 0x0005b000
        fe = 0x4080ca50 if phase == "PRE" else 0x4080c850
        require(force & 3 == 0 and words ==
                (route, gate, force, 0x66660000, ctrl, 0x04000000, 0, 0x40000000, fe),
                "route, isolation, map, MAC, root or FE endpoint")
        intervals.append(tuple(map(int, row.group(4, 5))))

    for (_, edge), before, after in zip(edges, intervals[:4:2], intervals[1:4:2]):
        begin, store, end = map(int, edge.group(3, 4, 5))
        require(begin <= before[0] < before[1] <= store <= after[0] < after[1] <= end,
                "ordered paired reads and store")
    for (_, snap), (_, sample), (begin, end) in zip(snapshots, timg, intervals[4:]):
        require(int(sample[5]) <= begin < end, "phase pair timestamp")
        require(int(snap[4].split("/")[11], 16) == 0x66660000, "phase state map")

    fe_released, start, disabled, fe_inverse = map(int, result.group(2, 3, 4, 5))
    post_rx, post_window = (int(row[3]) for _, row in snapshots[1:])
    require(intervals[4][1] <= fe_released <= int(set_edge[3]) < int(set_edge[5]) <= start
            <= post_rx < intervals[5][1] <= post_window < intervals[6][1] <= disabled
            <= int(restore_edge[3]) < int(restore_edge[5]) <= fe_inverse,
            "PRE, FE, selector and RX chronology")
    return counts


def report(counts):
    for phase, values in counts.items():
        print(f"D71_TIMG0 phase={phase} counts=" + "/".join(map(str, values)))
    print("D71_ROUTE_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE")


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
