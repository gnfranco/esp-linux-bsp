#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate one native D73 COEX-on-WIFIPWR ordinary gate trial."""
import argparse
from pathlib import Path
import re
import struct

from validate_d70 import records
from validate_d71 import RESULT, RESULT_TAG
from validate_d72 import EDGE as WIFIPWR_EDGE, EDGE_TAG as WIFIPWR_EDGE_TAG
from validate_d72 import PAIR as WIFIPWR_PAIR, PAIR_TAG as WIFIPWR_PAIR_TAG
from validate_d72 import _validate as validate_wifipwr, gate_evidence

EDGE_TAG = "S31_D73_EDGE "
PAIR_TAG = "S31_D73_PAIR "
ADMISSION_TAG = "S31_D73_ADMISSION "
EDGE = re.compile(WIFIPWR_EDGE.pattern.replace("D72", "D73"))
PAIR = re.compile(WIFIPWR_PAIR.pattern.replace("D72", "D73"))
ADMISSION = re.compile(ADMISSION_TAG + r"local_us=([0-9]+) session_ms=([0-9]+)")
# Background printk from the separate MMC driver can interleave with the
# deferred Wi-Fi records. Retain the original capture; only its exact,
# timestamped warning is outside the D73 protocol ordering.
MMC_LATENCY = re.compile(
    r"\[\s*[0-9]+\.[0-9]+\]\s+dwmmc_esp32s31 20342000\.mmc: Unexpected interrupt latency")


def require(ok, message):
    if not ok:
        raise RuntimeError(f"D73 {message}")


def validate(log, base):
    log = "\n".join(line for line in log.splitlines() if not MMC_LATENCY.fullmatch(line))
    counts = validate_wifipwr(log, base, expected_gates=(4, 7, 7))
    wifipwr_edges = records(log, WIFIPWR_EDGE_TAG, WIFIPWR_EDGE)
    wifipwr_pairs = records(log, WIFIPWR_PAIR_TAG, WIFIPWR_PAIR)
    _, result = records(log, RESULT_TAG, RESULT)[0]
    baseline = struct.unpack("<9I", bytes.fromhex(wifipwr_pairs[1][1][6]))
    require(baseline[2] == 4, "force endpoint")
    require(log.count("S31_D73_") == 7, "unexpected or missing evidence")
    edges, _ = gate_evidence(log, EDGE, PAIR, EDGE_TAG, PAIR_TAG, result[1],
                             baseline, (5, 7, 7, 5))
    admission = records(log, ADMISSION_TAG, ADMISSION)
    require(len(admission) == 1 and admission[0][1] is not None, "admission evidence")
    index, slack = admission[0]
    require(index < edges[0][0] and int(slack[1]) > 2_451_000 and int(slack[2]) > 2451,
            "admission budget or placement")
    require(edges[1][0] + 3 == wifipwr_edges[0][0], "edge evidence placement")
    require(int(wifipwr_edges[0][1][5]) <= int(edges[0][1][3])
            < int(edges[0][1][5]) <= int(result[3]) < int(result[4])
            <= int(edges[1][1][3]) < int(edges[1][1][5]) <= int(wifipwr_edges[1][1][3]),
            "COEX, WIFIPWR and verified RX chronology")
    return counts


def report(counts):
    for phase, values in counts.items():
        print(f"D73_TIMG0 phase={phase} counts=" + "/".join(map(str, values)))
    print("D73_COEX_ON_WIFIPWR_DIAGNOSTIC_PASS RC_SLOW=LIVE_OBSERVED_WITHIN_PRE")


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
