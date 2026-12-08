#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""One raw BRX_ERR sample before any explicit SDK getter, reference only."""
import re
import runpy
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
API=runpy.run_path(str(HERE/"validate-d74api.py"))
require=API["require"]
KEYS="attempted called pre post begin_us end_us before after clk_pre rst_pre clk_post rst_post addr word".split()
HEX={"clk_pre","rst_pre","clk_post","rst_post","addr","word"}

def record(text,tag,keys,hexkeys):
    rows=[line for line in text.splitlines() if line.startswith(tag+" ")]
    require(len(rows)==1,"one "+tag+" record")
    parts=rows[0].split()[1:]
    require(len(parts)==len(keys),"field count "+tag)
    d={}
    for part,key in zip(parts,keys):
        k,sep,v=part.partition("=")
        require(k==key and sep and re.fullmatch(r"[a-f0-9]{8}" if k in hexkeys else r"\d+",v),"field "+tag)
        d[k]=int(v,16 if k in hexkeys else 10)
    require(all(d[k] in (0,1) for k in ("attempted","called","pre","post")),"flag "+tag)
    if not d["attempted"]:
        require(not any(d[k] for k in d if k!="addr"),"unattempted data "+tag)
    else:
        require(d["pre"]==d["post"]==1,"guard "+tag)
        for p in ("pre","post"):
            require(d["clk_"+p]==0x0038e7ff and d["rst_"+p]==0,"clock/reset "+tag)
    return d,rows[0]

def first(text,n):
    raw,_=record(text,"D78BRX_RAW",KEYS,HEX)
    sdk,row=record(text,"D78BRX_SDK",API["KEYS"],API["HEX"])
    require(raw["addr"]==0x20104314,"S31 BRX_ERR word")
    m=re.findall(r"^D78BRX_BEACONS first=(\d+) second=(\d+) third=(\d+)$",text.replace("\r",""),re.M)
    require(len(m)==1,"one beacon timeline")
    times=list(map(int,m[0]))
    count=min(n["beacons"],3)
    require(count>0 and times[0]==n["first_beacon_us"],"first beacon")
    require(all(n["window_begin_us"]<=t<=n["last_beacon_us"]<n["window_end_us"] for t in times[:count]),"beacon bounds")
    require(all(a<=b for a,b in zip(times[:count],times[1:count])) and all(t==0 for t in times[count:]),"beacon order")
    if n["beacons"]<=3:
        require(times[count-1]==n["last_beacon_us"],"last beacon")
    if raw["called"]:
        require(raw["attempted"]==1 and raw["before"]==1 and raw["word"]!=0xffffffff,"raw trigger/word")
        require(times[0]<=raw["begin_us"]<=raw["end_us"]<n["window_end_us"]-20000 and raw["end_us"]-raw["begin_us"]<=1000,"raw bound")
        require(raw["before"]<=raw["after"]<=n["beacons"],"raw count")
    else:
        require(raw["word"]==0,"uncalled raw word")
    if sdk["called"]:
        checked,continued=API["observe"]("D74API "+row.split(" ",1)[1],n)
        require(checked==sdk and sdk["before"]==1 and sdk["end_us"]<n["window_end_us"]-20000,"SDK trigger/deadline")
        require(raw["called"]==1 and raw["after"]==1,"SDK before raw")
        require(raw["end_us"]<=sdk["begin_us"] and sdk["begin_us"]-raw["end_us"]<=1000,"raw/SDK adjacency")
    else:
        require(not any(sdk[k] for k in ("mpdu","end","data","agc","brx","nrx","status")),"uncalled SDK data")
        continued=False
    require(not sdk["attempted"] or (raw["called"] and raw["after"]==1),"SDK before raw")
    if not raw["called"] or not sdk["called"] or raw["after"]!=1 or sdk["after"]!=1 or count<2 or not continued:
        print("D78BRX_INCONCLUSIVE missing_or_interrupted_sequence LOCK_UNKNOWN")
        return False
    if not sdk["end_us"]<times[1]:
        print("D78BRX_INCONCLUSIVE beacon_order LOCK_UNKNOWN")
        return False
    low=raw["word"]&0x3ff
    print(f"D78BRX_VALUES word={raw['word']:08x} low10={low} sdk_brx={sdk['brx']}")
    if not 0<low==sdk["brx"]<0x3ff:
        print("D78BRX_INCONCLUSIVE low10_mismatch_or_boundary LOCK_UNKNOWN")
        return False
    print("D78BRX_S31_BRX_ERR_RAW_BEFORE_SDK_PASS RX_AFTER=OBSERVED LOCK_UNKNOWN")
    print("D78BRX_NATIVE_LIFECYCLE=UNVALIDATED")
    return True

def validate(text):
    route=runpy.run_path(str(HERE/"validate-idf-route.py"))
    n,_=route["validate"](text,HERE/"validate-reference.py")
    return first(text,n)

if __name__=="__main__":
    try:
        sys.exit(0 if validate(Path(sys.argv[1]).read_text(errors="replace")) else 2)
    except (ValueError,IndexError) as err:
        print("D78BRX_FAIL",err)
        sys.exit(1)
