#!/usr/bin/env python3
"""D68-C independent host validator; reception and vector acceptance separate."""
import re
import sys
from pathlib import Path

PHASES=("PRE","POST_RX","POST_WINDOW")
SNAP=re.compile(r"^D68C v1 phase=(PRE|POST_RX|POST_WINDOW) begin_us=(\d+) end_us=(\d+) attempted=([0-9a-f]{5}) valid=([0-9a-f]{5}) reason=([A-Z_]+) LOCK_UNKNOWN words=([0-9a-f]{8}(?:/[0-9a-f]{8}){16})$",re.M)
KEYS=("window_begin_us","window_end_us","enable_begin_us","disable_begin_us","disable_end_us","first_beacon_us","last_beacon_us","bad_metadata","other_mgmt","beacons","saturated","timing_ok","vectors_ok","channel_ok")
def require(value, label):
    if not value:
        raise ValueError(label)
def validate(text):
    text=text.replace("\r","")
    require(not re.search(r"Guru Meditation|assert failed|abort\(\)|ESP_ERROR_CHECK failed|panic'ed",text),"fault in reference")
    info=re.findall(r"^D68C idf=(.*?) phy=(.*?) chip_revision=(\d+) xtal_hz=(\d+) elf_sha256=([0-9a-f]{8,64}) primary=(\d+) second=(\d+) ps_set=(\S+) ps_get=(\S+) ps=(\d+) bw_set=(\S+) bw_get=(\S+) bw=(\d+)$",text,re.M)
    require(len(info)==1,"one provenance line")
    require(info[0][5:7]==("7","0"),"channel readback")
    require(bool(info[0][0]) and info[0][1] not in ("","unknown") and int(info[0][3])==40000000,"provenance")
    m=re.findall(r"^D68C window_begin_us=.*$",text,re.M)
    require(len(m)==1,"one window result")
    parts=m[0].split()[1:]
    require(len(parts)==len(KEYS),"window keys length")
    nums={}
    for token,key in zip(parts,KEYS):
        k,v=token.split("=")
        require(k==key and v.isdigit(),"window field")
        nums[k]=int(v)
    n=nums; begin=n["window_begin_us"]; end=n["window_end_us"]
    require(end-begin==400000 and n["enable_begin_us"]<=begin<end<=n["disable_begin_us"]<=n["disable_end_us"],"window order")
    require(n["saturated"]==0 and n["channel_ok"]==1,"window channel/capacity")
    require(n["beacons"]>0 and begin<=n["first_beacon_us"]<=n["last_beacon_us"]<end,"no verified beacon in window")
    # Third D68-C attempt logs up to eight metadata-only callbacks.
    diagnostics=re.findall(r"^D68C meta index=(\d+) state=(\d+) channel=(\d+) second=(\d+) sig_len=(\d+) dump_len=(\d+) fc=(\d+) reject_mask=([0-9a-f]{2})$",text,re.M)
    require(1<=len(diagnostics)<=8,"missing callback metadata")
    require([int(x[0]) for x in diagnostics]==list(range(len(diagnostics))),"metadata order")
    accepted=[]
    for row in diagnostics:
        i,state,ch,second,sig,dump,fc=map(int,row[:7])
        mask=int(row[7],16)
        expected=(1 if state!=0 else 0)|(2 if ch!=7 else 0)|(4 if second!=0 else 0)|(8 if dump<36 else 0)|(16 if sig<36 else 0)|(32 if abs(dump-sig)>4 else 0)
        require(mask==expected,"metadata rejection mismatch")
        if mask==0 and fc==128: accepted.append(row)
        if mask!=0: require(fc==256,"unsafe frame-control read")
    require(len(accepted)>=1,"no independently validated beacon metadata")
    require(len(accepted)<=n["beacons"],"count mismatch")
    print("D68C_BEACON_RX_PASS count="+str(n["beacons"]))
    lines=SNAP.findall(text)
    require(text.count("D68C") == len(info) + len(m) + len(diagnostics) + len(lines),
            "unexpected or malformed D68C evidence")
    require(len(lines)==3 and tuple(x[0] for x in lines)==PHASES,"phase sequence")
    require(all(x[3:6]==("1ffff","1ffff","OK") for x in lines),"invalid or partial vector")
    times=[tuple(map(int,x[1:3])) for x in lines]
    require(all(0<=e-b<=10000 for b,e in times),"snapshot timing")
    (p0,p1),(r0,r1),(w0,w1)=times
    require(p1<=n["enable_begin_us"]<=r0<=r1<=begin<end<=w0<=w1<=n["disable_begin_us"],"phase timeline")
    require(r0-n["enable_begin_us"]<=100000 and n["disable_end_us"]-r1<=500000 and n["timing_ok"]==n["vectors_ok"]==1,"bounded observation")
    require(all(all(word!="ffffffff" or i in (3,4) for i,word in enumerate(x[6].split("/"))) for x in lines),"suspect word")
    print("D68C_VECTOR_PASS LOCK_UNKNOWN")
    print("D68C_REFERENCE_PASS")
    return n

if __name__=="__main__":
    try: validate(Path(sys.argv[1]).read_text(errors="replace"))
    except (ValueError,IndexError) as e:
        print("D68C_REFERENCE_FAIL",e)
        sys.exit(1)
