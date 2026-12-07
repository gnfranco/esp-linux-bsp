#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""One raw MPDU word in SDK reference, not a Linux access contract."""
import re
import runpy
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
PAIR=runpy.run_path(str(HERE/"validate-d74pair.py"))
require=PAIR["require"]
KEYS="attempted called pre post begin_us end_us before after clk_pre rst_pre clk_post rst_post addr word".split()
HEX={"clk_pre","rst_pre","clk_post","rst_post","addr","word"}

def bridge(text,n):
    pair_ok=PAIR["pair"](text,n)
    rows=[line for line in text.splitlines() if line.startswith("D74BRIDGE ")]
    require(len(rows)==1,"one bridge record")
    parts=rows[0].split()[1:]
    require(len(parts)==len(KEYS),"bridge field count")
    d={}
    for part,key in zip(parts,KEYS):
        k,sep,v=part.partition("=")
        require(k==key and sep and re.fullmatch(r"[a-f0-9]{8}" if k in HEX else r"\d+",v),"bridge field")
        d[k]=int(v,16 if k in HEX else 10)
    require(d["addr"]==0x2010430c,"S31 MPDU word")
    require(all(d[k] in (0,1) for k in ("attempted","called","pre","post")),"bridge flag")
    if not d["attempted"]:
        require(not any(d[k] for k in d if k!="addr"),"unattempted data")
    else:
        require(d["pre"]==d["post"]==1,"raw guard failed")
        for p in ("pre","post"):
            require(d["clk_"+p]==0x0038e7ff and d["rst_"+p]==0,"raw clock/reset")
    if d["called"]:
        require(d["attempted"]==1 and d["before"]==2,"raw trigger")
        require(n["window_begin_us"]<=d["begin_us"]<=d["end_us"]<n["window_end_us"],"raw timeline")
        require(d["begin_us"]<n["window_end_us"]-20000 and d["end_us"]-d["begin_us"]<=1000,"raw bound")
        require(d["word"]!=0xffffffff,"suspect raw word")
    else:
        require(d["word"]==0,"uncalled raw word")
    if not pair_ok or not d["called"] or d["after"]!=2:
        print("D74BRIDGE_INCONCLUSIVE missing_or_interrupted_sequence LOCK_UNKNOWN")
        return False
    samples=[]
    for i,line in enumerate(x for x in text.splitlines() if x.startswith("D74PAIR ")):
        s=dict(p.split("=") for p in line.split()[1:])
        require(s["index"]==str(i),"pair index")
        for p in ("pre","post"):
            require(s["clk_"+p]=="0038e7ff" and s["rst_"+p]=="00000000","SDK exact clock/reset")
        samples.append(s)
    a,b=samples
    m=re.search(r"^D74PAIR_BEACONS first=(\d+) second=(\d+) third=(\d+)$",text.replace("\r",""),re.M)
    require(m is not None,"beacon times")
    first,second,third=map(int,m.groups())
    require(int(a["end_us"])<second<=d["begin_us"]<=d["end_us"]<=int(b["begin_us"])<=int(b["end_us"])<third,"raw bridge order")
    require(int(b["begin_us"])-d["end_us"]<=1000,"raw/SDK adjacency")
    av,bv=int(a["mpdu"]),int(b["mpdu"])
    low=d["word"]&0xffff
    print(f"D74BRIDGE_VALUES mpdu_a={av} raw={d['word']:08x} raw_low16={low} mpdu_b={bv}")
    if not 0<av<low==bv<0xffff:
        print("D74BRIDGE_INCONCLUSIVE no_strict_low16_agreement LOCK_UNKNOWN")
        return False
    print("D74BRIDGE_S31_MPDU_LOW16_WITNESS_PASS LOCK_UNKNOWN")
    print("D74BRIDGE_LINUX_ACCESS_CONTRACT=UNVALIDATED")
    return True


def validate(text):
    route=runpy.run_path(str(HERE/"validate-idf-route.py"))
    n,_=route["validate"](text,HERE/"validate-reference.py")
    return bridge(text,n)


if __name__=="__main__":
    try:
        sys.exit(0 if validate(Path(sys.argv[1]).read_text(errors="replace")) else 2)
    except (ValueError,IndexError) as err:
        print("D74BRIDGE_FAIL",err)
        sys.exit(1)
