#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A single vendor getter snapshot is evidence, not counter semantics."""
import re
import runpy
import sys
from pathlib import Path

KEYS = "attempted called pre post status begin_us end_us before after clk_pre rst_pre clk_post rst_post mpdu end data agc brx nrx".split()
HEX = {"clk_pre", "rst_pre", "clk_post", "rst_post"}

def require(ok, label):
    if not ok:
        raise ValueError(label)

def observe(text, n):
    rows = [line for line in text.splitlines() if line.startswith("D74API ")]
    require(len(rows) == 1, "one observation record")
    parts = rows[0].split()[1:]
    require(len(parts) == len(KEYS), "observation field count")
    d = {}
    for part, key in zip(parts, KEYS):
        k, sep, v = part.partition("=")
        require(k == key and sep and re.fullmatch(r"[a-f0-9]{8}" if k in HEX else r"\d+", v), "observation field")
        d[k] = int(v, 16 if k in HEX else 10)
    require(d["attempted"] == d["called"] == d["pre"] == d["post"] == 1, "observation not executed or guard failed")
    require(d["status"] == 0, "SDK getter error")
    for p in ("pre", "post"):
        require(d["clk_"+p] != 0xffffffff and d["rst_"+p] != 0xffffffff, "suspect guard read")
        require(d["clk_"+p] & 0x600 == 0x600 and d["rst_"+p] & 0x300 == 0, "MAC clock/reset guard")
    require(n["window_begin_us"] <= n["first_beacon_us"] <= d["begin_us"] <= d["end_us"] < n["window_end_us"], "observation timeline")
    require(d["begin_us"] < n["window_end_us"] - 20000 and d["end_us"] - d["begin_us"] <= 1000, "bounded getter")
    require(0 < d["before"] <= d["after"] <= n["beacons"], "callback count")
    require(all(0 <= d[k] <= 0xffff for k in ("mpdu", "end", "data")), "16-bit counter")
    require(all(0 <= d[k] <= 0x3ff for k in ("agc", "brx", "nrx")), "10-bit counter")
    continued = n["beacons"] > d["after"] and n["last_beacon_us"] > d["end_us"]
    print("D74API_SNAPSHOT_PASS " + " ".join(f"{k}={d[k]}" for k in ("mpdu", "end", "data", "agc", "brx", "nrx")))
    print("D74API_RX_AFTER=" + ("OBSERVED" if continued else "NOT_OBSERVED"))
    print("D74API_COUNTER_SEMANTICS=UNVALIDATED LOCK_UNKNOWN")
    return d, continued

def validate(text):
    route = runpy.run_path(str(Path(__file__).with_name("validate-idf-route.py")))
    n, _ = route["validate"](text, Path(__file__).with_name("validate-reference.py"))
    return observe(text, n)

if __name__ == "__main__":
    try:
        validate(Path(sys.argv[1]).read_text(errors="replace"))
    except (ValueError, IndexError) as err:
        print("D74API_SNAPSHOT_FAIL", err)
        sys.exit(1)
