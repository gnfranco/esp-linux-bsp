#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Two SDK snapshots, with strict live RX ordering, not raw MMIO qualification."""
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = runpy.run_path(str(HERE / "validate-d74api.py"))
require = API["require"]


def pair(text, n):
    rows = [line for line in text.splitlines() if line.startswith("D74PAIR ")]
    require(len(rows) == 2, "two observation records")
    matches = re.findall(r"^D74PAIR_BEACONS first=(\d+) second=(\d+) third=(\d+)$", text.replace("\r", ""), re.M)
    require(len(matches) == 1, "one beacon timeline")
    times = list(map(int, matches[0]))
    require(times[0] == n["first_beacon_us"], "first beacon time")
    count = min(n["beacons"], 3)
    require(all(n["window_begin_us"] <= t <= n["last_beacon_us"] < n["window_end_us"] for t in times[:count]), "beacon bounds")
    require(all(a <= b for a,b in zip(times[:count], times[1:count])), "beacon order")
    require(all(t == 0 for t in times[count:]), "unexpected beacon time")
    if n["beacons"] <= 3:
        require(times[count-1] == n["last_beacon_us"], "last beacon time")
    samples=[]
    for i, row in enumerate(rows):
        prefix=f"D74PAIR index={i} "
        require(row.startswith(prefix), "observation index")
        payload=row[len(prefix):]
        parts=payload.split()
        require(len(parts)==len(API["KEYS"]), "observation field count")
        d={}
        for part,key in zip(parts,API["KEYS"]):
            k,sep,v=part.partition("=")
            require(k==key and sep and re.fullmatch(r"[a-f0-9]{8}" if k in API["HEX"] else r"\d+",v), "observation field")
            d[k]=int(v,16 if k in API["HEX"] else 10)
        require(all(d[k] in (0,1) for k in ("attempted","called","pre","post")), "observation flag")
        if not d["attempted"]:
            require(not any(d.values()),"unattempted nonzero record")
        else:
            require(d["pre"] == d["post"] == 1, "guard failed")
        if d["called"]:
            checked,_=API["observe"]("D74API "+payload,n)
            require(checked==d and d["before"]==i+1, "wrong sample trigger")
        else:
            require(not any(d[k] for k in ("mpdu","end","data","agc","brx","nrx","status")), "uncalled getter data")
        samples.append(d)
    s0,s1=samples
    require(not s1["attempted"] or (s0["called"] and s0["after"]==1), "second without successful first")
    if not s0["called"] or not s1["called"] or count < 3:
        print("D74PAIR_INCONCLUSIVE missing_call_or_third_beacon LOCK_UNKNOWN")
        return False
    if not (times[0] <= s0["begin_us"] <= s0["end_us"] < times[1] <= s1["begin_us"] <= s1["end_us"] < times[2] and s0["after"]==1 and s1["after"]==2):
        print("D74PAIR_INCONCLUSIVE live_order LOCK_UNKNOWN")
        return False
    fields=[key for key in ("mpdu","end") if s0[key]<s1[key]<0xffff]
    print("D74PAIR_VALUES "+" ".join(f"{key}={s0[key]}/{s1[key]}" for key in ("mpdu","end","data","agc","brx","nrx")))
    if not fields:
        print("D74PAIR_INCONCLUSIVE no_strict_below_ceiling_rise LOCK_UNKNOWN")
        return False
    print("D74PAIR_LIVE_MAC_STAT_CHANGE_PASS fields="+",".join(fields)+" LOCK_UNKNOWN")
    print("D74PAIR_RAW_ACCESS_SEMANTICS=UNVALIDATED")
    return True


def validate(text):
    route=runpy.run_path(str(HERE/"validate-idf-route.py"))
    n,_=route["validate"](text,HERE/"validate-reference.py")
    return pair(text,n)


if __name__=="__main__":
    try:
        # Distinguish incomplete discriminant from a malformed/unsafe trial.
        sys.exit(0 if validate(Path(sys.argv[1]).read_text(errors="replace")) else 2)
    except (ValueError,IndexError) as err:
        print("D74PAIR_FAIL",err)
        sys.exit(1)
