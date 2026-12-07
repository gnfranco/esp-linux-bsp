#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the pre-enable and beacon-bracketed D76 reference observations."""
import argparse
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
D75 = runpy.run_path(str(HERE / "validate-d75.py"))
D68 = runpy.run_path(str(HERE / "validate-reference.py"))
require = D75["require"]

PRE = re.compile(
    r"D76_PRE begin_us=([0-9]+) end_us=([0-9]+)"
    r" addr=20109c18 clk_pre=([0-9a-f]{8}) rst_pre=([0-9a-f]{8}) (.*)"
)
REFUSAL = "read=0 pre=0 status=NOT_QUALIFIED"
PAIR = re.compile(
    r"read=1 pre=1 post=1 clk_post=0038e7ff rst_post=00000000"
    r" words=([0-9a-f]{8})/([0-9a-f]{8})"
)
GUARD = "guard=RF_ACTIVE_CLK_0038e7ff_RST_00000000"
MAX_PRE_DURATION_US = 1000
MAX_PRE_TO_ENABLE_US = 1000


def compare_field(name, pre, live, shift, mask):
    before = (pre >> shift) & mask
    after = (live >> shift) & mask
    pre_state = "PRESENT" if before else "CLEAR"
    live_state = "PRESENT" if after else "CLEAR"
    change = "UNCHANGED" if before == after else "CHANGED"
    return f"{name} pre={before}({pre_state}) live={after}({live_state}) change={change}"


def validate(text):
    text = text.replace("\r\n", "\n")
    require("\r" not in text, "unexpected carriage return")
    live_word = D75["validate"](text)
    rows = text.split("\n")
    pre_indices = [i for i, row in enumerate(rows) if "D76_" in row]
    require(len(pre_indices) == 1, "expected one pre-enable record")
    pre_index = pre_indices[0]
    live_index = next(i for i, row in enumerate(rows) if "D75_BB_CFG" in row)
    pre = PRE.fullmatch(rows[pre_index])
    require(pre and pre_index < live_index, "invalid pre-enable record or order")
    begin, end = map(int, pre.group(1, 2))
    clk, rst, observation = pre.group(3, 4, 5)

    snapshot_end = int(D68["SNAP"].findall(text)[0][2])
    window = next(row for row in rows if row.startswith("D68C window_begin_us="))
    enable = int(dict(token.split("=") for token in window.split()[1:])["enable_begin_us"])
    require(snapshot_end <= begin <= end < enable, "pre-enable timeline")
    require(end - begin <= MAX_PRE_DURATION_US and enable - end <= MAX_PRE_TO_ENABLE_US,
            "pre-enable duration or gap")

    live_begin, live_end = map(int, D75["SAMPLE"].fullmatch(rows[live_index]).group(1, 2))
    beacons = next(row for row in rows if "D75_BEACONS" in row)
    first, second = map(int, D75["BEACONS"].fullmatch(beacons).group(1, 2))
    require(enable < first < live_begin <= live_end < second,
            "live pair must be strictly bracketed by the first two beacons")

    timeline = (f"pre_begin_us={begin} pre_end_us={end} enable_begin_us={enable} "
                f"first_beacon_us={first} live_begin_us={live_begin} "
                f"live_end_us={live_end} second_beacon_us={second}")
    if observation == REFUSAL:
        return (f"D76_INCONCLUSIVE pre=NOT_QUALIFIED read=0 reason=PRE_GUARD "
                f"clk_pre={clk} rst_pre={rst} live_pair=STABLE {GUARD} {timeline}",)

    pair = PAIR.fullmatch(observation)
    require(pair and (clk, rst) == ("0038e7ff", "00000000"), "pre-enable guard or pair")
    pre_word, repeated = (int(value, 16) for value in pair.groups())
    require(pre_word == repeated and pre_word != 0xffffffff, "invalid pre-enable words")

    return (
        f"D76_REFERENCE_PASS pre_pair=STABLE live_pair=STABLE {GUARD} {timeline}",
        compare_field("BIT28", pre_word, live_word, 28, 1),
        compare_field("BITS11_13", pre_word, live_word, 11, 7),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    try:
        # Keep malformed line endings visible to the strict record parser.
        with args.capture.open(errors="replace", newline="") as capture:
            report = validate(capture.read())
    except OSError:
        parser.exit(1, "D76_FAIL unable to read capture\n")
    except (ValueError, IndexError):
        parser.exit(1, "D76_FAIL invalid or unqualified capture\n")
    print(*report, sep="\n")


if __name__ == "__main__":
    main()
