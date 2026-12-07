#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate one native D72 WIFIPWR ordinary gate trial."""
import argparse
from pathlib import Path
import re
import struct

from validate_d68 import RECORD as SNAPSHOT, TAG as SNAPSHOT_TAG
from validate_d70 import records
from validate_d71 import EDGE as ROUTE_EDGE, EDGE_TAG as ROUTE_EDGE_TAG
from validate_d71 import PAIR as ROUTE_PAIR, PAIR_TAG as ROUTE_PAIR_TAG
from validate_d71 import RESULT, RESULT_TAG, _validate as validate_route

EDGE_TAG = "S31_D72_EDGE "
PAIR_TAG = "S31_D72_PAIR "
EDGE = re.compile(ROUTE_EDGE.pattern.replace("D71", "D72").replace("2010f00c", "2010f018"))
PAIR = re.compile(ROUTE_PAIR.pattern.replace("D71", "D72"))
GATES = (4, 5, 5)


def require(ok, message):
    if not ok:
        raise RuntimeError(f"D72 {message}")


def validate(log, base):
    require("S31_D73_" not in log, "unexpected D73 evidence")
    return _validate(log, base, expected_gates=GATES)


def _validate(log, base, *, expected_gates):
    counts = validate_route(log, base, expected_gates=expected_gates)
    route_edges = records(log, ROUTE_EDGE_TAG, ROUTE_EDGE)
    route_pairs = records(log, ROUTE_PAIR_TAG, ROUTE_PAIR)
    _, result = records(log, RESULT_TAG, RESULT)[0]
    # The selector set's verified after-pair is the baseline for both gate edges.
    baseline = struct.unpack("<9I", bytes.fromhex(route_pairs[1][1][6]))
    edges, _ = gate_evidence(log, EDGE, PAIR, EDGE_TAG, PAIR_TAG, result[1],
                             baseline, (4, 5, 5, 4))
    require(route_edges[0][0] == edges[1][0] + 3, "gate evidence placement")
    require(int(route_edges[0][1][5]) <= int(edges[0][1][3])
            < int(edges[0][1][5]) <= int(result[3]) < int(result[4])
            <= int(edges[1][1][3]) < int(edges[1][1][5]) <= int(route_edges[1][1][3]),
            "route, gate and verified RX chronology")
    post_window = records(log, SNAPSHOT_TAG, SNAPSHOT)[2][1]
    post_rx_pair = route_pairs[5][1]
    require(int(post_window[3]) - int(post_rx_pair[5]) >= 200_000_000,
            "controlled hold after the POST_RX pair")
    return counts



def gate_evidence(log, edge_pattern, pair_pattern, edge_tag, pair_tag, generation,
                  baseline, endpoints):
    edges = records(log, edge_tag, edge_pattern)
    pairs = records(log, pair_tag, pair_pattern)
    require(len(edges) == 2 and len(pairs) == 4 and all(row for _, row in edges + pairs),
            "missing or malformed gate evidence")
    require(tuple(row[2] for _, row in edges) == ("SET", "RESTORE"), "edge order")
    require(all(row[1] == generation for _, row in edges + pairs), "lease identity")
    require([index for index, _ in pairs] == [index + step for index, _ in edges for step in (1, 2)]
            and edges[1][0] == edges[0][0] + 3, "gate evidence placement")

    intervals = []
    for (_, row), (phase, side, gate) in zip(pairs, (
            ("SET", "before", endpoints[0]), ("SET", "after", endpoints[1]),
            ("RESTORE", "before", endpoints[2]), ("RESTORE", "after", endpoints[3]))):
        require(row.group(2, 3) == (phase, side), "pair identity")
        require(row[6] == row[7], "unstable gate pair")
        require(struct.unpack("<9I", bytes.fromhex(row[6])) ==
                (baseline[0], gate, *baseline[2:]), "gate edge policy")
        intervals.append(tuple(map(int, row.group(4, 5))))

    for (_, row), before, after in zip(edges, intervals[::2], intervals[1::2]):
        begin, store, end = map(int, row.group(3, 4, 5))
        require(begin <= before[0] < before[1] <= store <= after[0] < after[1] <= end,
                "ordered gate pairs and store")
    return edges, pairs

def report(counts):
    for phase, values in counts.items():
        print(f"D72_TIMG0 phase={phase} counts=" + "/".join(map(str, values)))
    print("D72_WIFIPWR_GATE_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE")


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
