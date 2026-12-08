#!/usr/bin/env python3
"""Validate D82 records without a build or SDK.

The physical harness runs validate-idf-route.py on the same capture. That
validator invokes validate-reference.py for the passive reception and vectors.
"""
import re
import sys
from pathlib import Path


PHASE_FIELDS = "sampled begin_us end_us pair_match default_match index0 index1 bit9"
TUPLE_FIELDS = ("default_match", "index0", "index1", "bit9")
WINDOW_FIELDS = (
    "window_begin_us window_end_us enable_begin_us disable_begin_us disable_end_us "
    "first_beacon_us last_beacon_us bad_metadata other_mgmt beacons saturated "
    "timing_ok vectors_ok channel_ok"
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def record(line, tag, fields):
    keys = fields.split()
    prefix, *parts = line.split()
    require(prefix == tag and len(parts) == len(keys), f"{tag} field count")
    result = {}
    for part, key in zip(parts, keys):
        name, sep, value = part.partition("=")
        require(name == key and sep and re.fullmatch(r"[0-9]{1,19}", value),
                f"{tag} field {key}")
        result[key] = int(value)
    return result


def validate(text):
    require(not re.search(r"Guru Meditation|assert failed|abort\(\)|ESP_ERROR_CHECK failed|panic'ed", text),
            "fault in reference")
    lines = text.splitlines()
    rows = [line for line in lines if line.startswith("D82GAIN")]
    if rows == ["D82GAIN_REFUSED setup_readback"]:
        raise ValueError("setup readback refused")
    require(len(rows) == 4, "expected one setup, PRE, LIVE and bracket record")
    setup = record(rows[0], "D82GAIN_SETUP", "end_us primary second enabled")
    pre = record(rows[1], "D82GAIN_PRE", PHASE_FIELDS)
    live = record(rows[2], "D82GAIN_LIVE", PHASE_FIELDS)
    bracket = record(rows[3], "D82GAIN_BRACKET", "before after phase_match first second third")

    windows = [line for line in lines if line.startswith("D68C window_begin_us")]
    require(len(windows) == 1, "one D68 window")
    window = record(windows[0], "D68C", WINDOW_FIELDS)
    snapshots = [line for line in lines if line.startswith("D68C v1 phase=PRE")]
    require(len(snapshots) == 1, "one D68 PRE snapshot")
    snap = re.fullmatch(r"D68C v1 phase=PRE begin_us=([0-9]{1,19}) end_us=([0-9]{1,19}) .*",
                        snapshots[0])
    require(snap, "D68 PRE snapshot timing")
    snap_begin, snap_end = map(int, snap.groups())

    require((setup["primary"], setup["second"], setup["enabled"]) == (7, 0, 0),
            "setup channel/promiscuous readback")
    begin, deadline = window["window_begin_us"], window["window_end_us"]
    enable, disable = window["enable_begin_us"], window["disable_begin_us"]
    require(deadline - begin == 400_000 and enable <= begin < deadline
            <= disable <= window["disable_end_us"], "window timing")
    require(window["channel_ok"] == 1 and window["saturated"] == 0, "window flags")

    for name, phase in (("PRE", pre), ("LIVE", live)):
        require(all(phase[key] in (0, 1)
                    for key in ("sampled", "pair_match", "default_match", "bit9")),
                f"{name} flags")
        require(phase["sampled"] == 1, f"{name} sample missing")
        require(0 <= phase["end_us"] - phase["begin_us"] <= 1000, f"{name} duration")
        require(phase["index0"] <= 79 and phase["index1"] <= 79, f"{name} index range")
        require(phase["pair_match"] == 1, f"{name} inner mismatch")
    require(0 < setup["end_us"] <= snap_begin <= snap_end <= pre["begin_us"]
            <= pre["end_us"] <= enable, "PRE setup/enable timing")
    require(bracket["phase_match"] == 1 and all(pre[key] == live[key] for key in TUPLE_FIELDS),
            "PRE/LIVE mismatch")
    require(bracket["before"] == bracket["after"] == 1, "LIVE beacon counts")

    count = window["beacons"]
    first, second, third = (bracket[key] for key in ("first", "second", "third"))
    last = window["last_beacon_us"]
    require(2 <= count <= 65535 and first == window["first_beacon_us"]
            and begin <= first <= live["begin_us"] <= live["end_us"] < second <= last < deadline,
            "LIVE beacon bracket")
    require(live["end_us"] < deadline - 20_000, "LIVE deadline margin")
    require((count == 2 and third == 0 and second == last)
            or (count == 3 and second <= third == last)
            or (count > 3 and second <= third <= last), "accepted beacon timeline")

    bootstrap = "79/79_bootstrap_compatible" if pre["index0"] == pre["index1"] == 79 else "lower_index_nonbootstrap"
    marker = "generation_completion_marker_may_be_retained" if pre["bit9"] else "clear_inconclusive"
    return (f"D82GAIN_PASS sampled_agreement bit9={pre['bit9']} "
            f"default_match={pre['default_match']} indices={pre['index0']}/{pre['index1']} "
            f"{marker} {bootstrap}")


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage: validate-d82gain.py CAPTURE")
        print(validate(Path(sys.argv[1]).read_text(errors="replace")))
    except (OSError, ValueError) as err:
        print("D82GAIN_FAIL", err)
        sys.exit(1)
