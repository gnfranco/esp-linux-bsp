#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify the exact private ECO0 frequency-reset and delay ROM fingerprints."""
import hashlib
import pathlib
import struct
import sys
from collections import defaultdict

def verify(snapshot, rommap):
    rows = defaultdict(list)
    entries = []
    for line in snapshot.splitlines():
        p = line.split()
        if p[0] == "ROM_ENTRY":
            entries.append(p)
        elif p[0] == "ROM_WORD":
            rows[p[1]].append(tuple(int(x,16) for x in p[2:]))
        else:
            raise ValueError("unexpected record")
    if entries != [["ROM_ENTRY","freq_reset","2f80127c","0432306f","2f824abe"]]:
        raise ValueError("ROM entry mismatch")
    if "phy_freq_module_resetn = 0x2f80127c;" not in rommap or set(rows)!={"freq_reset","helper"}:
        raise ValueError("ROM map or snapshot mismatch")
    for name,target,digest in (
        ("freq_reset",0x2f824abe,"52fb1d5614694036ad9eb2df134f7a1be00f272bed4b1bdad40276b479f99dc7"),
        ("helper",0x2f8036b8,"1318ffb6316e019f46c48adcb59e33f27dce82b43417b5ec2895ccd8ae973691")):
        base=target&~3
        seq=rows[name]
        if [a for a,_ in seq]!=list(range(base,base+128,4)):
            raise ValueError("word order")
        data=b"".join(struct.pack("<I",w) for _,w in seq)[target-base:target-base+28]
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError("body fingerprint")
    print("S31_ROM_FREQ_RESET_FINGERPRINT_PASS 2/2")

if __name__=="__main__":
    snapshot=pathlib.Path(sys.argv[1]).read_text()
    rommap=pathlib.Path(sys.argv[2]).read_text()
    verify(snapshot,rommap)
    first=next(x for x in snapshot.splitlines() if x.startswith("ROM_WORD freq_reset 2f824ac0 "))
    parts=first.split()
    parts[-1]=f"{int(parts[-1],16)^1:08x}"
    for s,m in ((snapshot.replace("0432306f","043230ef"),rommap),
                (snapshot.replace(first," ".join(parts)),rommap),
                (snapshot,rommap.replace("phy_freq_module_resetn = 0x2f80127c;","phy_freq_module_resetn = 0;"))):
        try:
            verify(s,m)
        except ValueError:
            continue
        raise ValueError("negative accepted")
    print("S31_ROM_FREQ_RESET_NEGATIVES_PASS 3/3")
