#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the D69 clock experiment independently of frame evidence."""
import argparse
from pathlib import Path
import re

from validate_d68 import RECORD, TAG, validate as validate_d68

COEX_EDGE = "S31_MAC_RX_COEX_VERIFIED "
COEX_OUTCOME = "S31_MAC_RX_COEX "
LPCON_CLOCK = 10
EDGE = re.compile(
    COEX_EDGE + r"edge=(set|restore) addr=2010f018 from=([0-9a-f]{8})"
    r" to=([0-9a-f]{8}) ns=([1-9][0-9]*) ctrl=0005b000"
)


def validate(log, base):
    summary = validate_d68(log, base)
    lines = log.splitlines()

    def records(tag):
        return [(index, line[line.index(tag):])
                for index, line in enumerate(lines) if tag in line]

    edges = [(index, EDGE.fullmatch(line)) for index, line in records(COEX_EDGE)]
    if len(edges) != 2 or any(match is None for _, match in edges):
        raise RuntimeError("D69 missing or invalid COEX edges")
    (set_index, set_edge), (restore_index, restore_edge) = edges
    if (set_edge.group(1, 2, 3), restore_edge.group(1, 2, 3)) != (
        ("set", "00000004", "00000006"), ("restore", "00000006", "00000004")
    ):
        raise RuntimeError("D69 COEX edge values")

    outcomes = records(COEX_OUTCOME)
    if len(outcomes) != 1 or outcomes[0][1] != COEX_OUTCOME + "outcome=verified attempted=1 restored=1":
        raise RuntimeError("D69 COEX rollback outcome")
    arm, disable = (index for index, _ in records("S31_MAC_RX_WINDOW_STORE "))
    _, fe_restore = (index for index, _ in records("S31_MAC_RX_RELEASE_STORE "))
    fe_release_verified = records("S31_MAC_RX_RELEASE_VERIFIED ")[0][0]
    summary_index = records("S31_MAC_RX_WINDOW outcome=")[0][0]
    if not (fe_release_verified < set_index < arm < disable < restore_index < fe_restore
            < outcomes[0][0] < summary_index):
        raise RuntimeError("D69 COEX edge placement")

    snapshots = [RECORD.fullmatch(line) for _, line in records(TAG)]
    pre, post_rx, post_window = (int(match[3]) for match in snapshots)
    if not pre < int(set_edge[4]) < post_rx <= post_window < int(restore_edge[4]):
        raise RuntimeError("D69 COEX edge timestamps")
    vectors = [[int(word, 16) for word in match[4].split("/")] for match in snapshots]
    baseline = vectors[0]
    if baseline[LPCON_CLOCK] != 4:
        raise RuntimeError("D69 PRE LPCON baseline")
    expected = baseline.copy()
    expected[LPCON_CLOCK] |= 2
    if any(vector != expected for vector in vectors[1:]):
        raise RuntimeError("D69 active vector differs outside the COEX bit or missed the gate")

    return re.search(r" evidence=(no-frame-evidence|raw-candidate) ", summary)[1]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--base", required=True, type=lambda value: int(value, 0),
                        help="DMA base from S31_RX_DMA_PREP")
    args = parser.parse_args()
    try:
        evidence = validate(args.log.read_text(), args.base)
    except RuntimeError as err:
        parser.exit(1, f"{err}\n")
    print("D69_CLOCK_TRANSITION_ROLLBACK_PASS")
    print(f"D69_FRAME_EVIDENCE {evidence}")
