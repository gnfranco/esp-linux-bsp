#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify private ECO0 RF-init ROM samples against the pinned map."""
import hashlib
import pathlib
import struct
import sys
from collections import defaultdict

PINS = {
    "open_fe_bb_clk": ("phy_open_fe_bb_clk",0x2f80131c,0x2f823ec0,"fd2efdc2467681a8f62f04b18b0adcfaeed31a4ba0555b33f5363752dc0f43f6"),
    "bbpll_cal": ("phy_bbpll_cal",0x2f801420,0x2f827dbc,"b9b7af1f29d4e12aec9d46a2c2b5a8d84c6c4c6b39f67a87bda9267868588185"),
    "pbus_clear": ("phy_pbus_clear_reg",0x2f80134c,0x2f824572,"a68d1f4748447b51b1dc0249ac891fb0bc03f5141853ee281ea3d8b628f5adc8"),
    "i2c_clk_sel": ("phy_i2c_clk_sel",0x2f8012bc,0x2f829f1c,"193eb6e389e53567f808a788e030e89dfcc912e42788973f8260bd9de18c80c5"),
    "i2cmst_reg_init": ("phy_i2cmst_reg_init",0x2f8013c4,0x2f8276c4,"91166f64e5ab5101849baf579210a4b208e4c59d6f74378d0d9249cd9f5b7634"),
}

def require(ok, why):
    if not ok:
        raise ValueError(why)

def verify(snapshot, rommap):
    rows = defaultdict(list)
    entries = {}
    for line in snapshot.splitlines():
        p = line.split()
        name = p[1]
        require(name in PINS, "unknown routine")
        if p[0] == "ROM_ENTRY":
            addr, word, target = (int(x,16) for x in p[2:])
            require(name not in entries and word & 0xfff == 0x6f,"JAL")
            imm = ((word >> 31) << 20) | (((word >> 12) & 255) << 12) | (((word >> 20) & 1) << 11) | (((word >> 21) & 1023) << 1)
            if imm & (1 << 20):
                imm -= 1 << 21
            require(addr + imm == target,"target")
            entries[name] = addr,target
        elif p[0] == "ROM_WORD":
            rows[name].append(tuple(int(x,16) for x in p[2:]))
        else:
            raise ValueError("unexpected record")
    require(set(entries)==set(rows)==set(PINS),"incomplete sample")
    for name,(sym,addr,target,digest) in PINS.items():
        require(f"{sym} = 0x{addr:x};" in rommap,"map")
        require(entries[name]==(addr,target),"entry pin")
        base=target&~3
        seq=rows[name]
        require([a for a,_ in seq]==list(range(base,base+256,4)),"word order")
        data=b"".join(struct.pack("<I",w) for _,w in seq)[target-base:]
        require(hashlib.sha256(data).hexdigest()==digest,"body sample fingerprint")
    print("S31_ROM_RF_INIT_FINGERPRINT_PASS 5/5")

if __name__=="__main__":
    snapshot=pathlib.Path(sys.argv[1]).read_text()
    rommap=pathlib.Path(sys.argv[2]).read_text()
    verify(snapshot,rommap)
    first=next(x for x in snapshot.splitlines() if x.startswith("ROM_WORD bbpll_cal "))
    parts=first.split()
    parts[-1]=f"{int(parts[-1],16)^1:08x}"
    for s,m in ((snapshot.replace("3a52206f","3a5220ef"),rommap),
                (snapshot.replace(first," ".join(parts)),rommap),
                (snapshot,rommap.replace("phy_bbpll_cal = 0x2f801420;","phy_bbpll_cal = 0;"))):
        try:
            verify(s,m)
        except ValueError:
            continue
        raise ValueError("negative accepted")
    print("S31_ROM_RF_INIT_NEGATIVE_TESTS_PASS 3/3")
