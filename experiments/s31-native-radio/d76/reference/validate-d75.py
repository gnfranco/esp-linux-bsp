#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Qualify one passive S31 Wi-Fi BB config read pair."""
import argparse
from contextlib import redirect_stdout
import io
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
SAMPLE = re.compile(
    r"D75_BB_CFG attempted=1 read=1 pre=1 post=1"
    r" begin_us=([0-9]+) end_us=([0-9]+) before=1 after=1"
    r" clk_pre=0038e7ff rst_pre=00000000 clk_post=0038e7ff rst_post=00000000"
    r" addr=20109c18 words=([0-9a-f]{8})/([0-9a-f]{8})"
)
BEACONS = re.compile(r"D75_BEACONS first=([0-9]+) second=([0-9]+) third=([0-9]+)")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate(text):
    text = text.replace("\r\n", "\n")
    rows = [line for line in text.split("\n") if "D75_" in line]
    require(len(rows) == 2, "expected one sample and one beacon timeline")
    sample = SAMPLE.fullmatch(rows[0])
    timeline = BEACONS.fullmatch(rows[1])
    require(sample and timeline, "invalid sample, live guard or beacon record")

    route = runpy.run_path(str(HERE / "validate-idf-route.py"))
    # Report only the qualified D75 result, without relaying capture text.
    with redirect_stdout(io.StringIO()):
        n, routes = route["validate"](text, HERE / "validate-reference.py")
    require(routes == [1, 1, 1], "unexpected reference LP route")

    first, second, third = map(int, timeline.groups())
    begin, end = map(int, sample.group(1, 2))
    word, repeated = (int(value, 16) for value in sample.group(3, 4))
    require(word == repeated and word != 0xffffffff, "invalid or mismatched word pair")
    require(n["beacons"] >= 2 and first == n["first_beacon_us"], "missing bracketing beacons")
    require(n["window_begin_us"] <= first <= begin <= end < second
            <= n["last_beacon_us"] < n["window_end_us"], "sample or beacon order")
    require(end - begin <= 1000 and end < n["window_end_us"] - 20000,
            "sample deadline or duration")
    if n["beacons"] == 2:
        require(third == 0 and second == n["last_beacon_us"], "two-beacon timeline")
    else:
        require(second <= third <= n["last_beacon_us"], "third beacon order")
        if n["beacons"] == 3:
            require(third == n["last_beacon_us"], "three-beacon timeline")
    return word


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    try:
        word = validate(args.capture.read_text(errors="replace"))
    except OSError:
        parser.exit(1, "D75_FAIL unable to read capture\n")
    except (ValueError, IndexError):
        parser.exit(1, "D75_FAIL invalid or unqualified capture\n")
    state = "SET" if word & 2 else "CLEAR"
    print(f"D75_REFERENCE_PASS WIFI_BB_CFG=0x{word:08x} BIT1={state} LOCK_UNKNOWN")


if __name__ == "__main__":
    main()
