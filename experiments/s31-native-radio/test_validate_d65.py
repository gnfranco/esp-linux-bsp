#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
from validate_d65 import validate
import struct
base=0x2f034000
def fixture(changed=False):
    lines=["S31_MAC_RX_WINDOW_RAW phase=before next=00000000 last=00000000 event=00000000",
        "S31_MAC_RX_WINDOW_ACTIVE fe=4080ca50 pa=01017e00/00040000 clk1=001be7ff",
        "S31_MAC_RX_WINDOW_STORE attempt=1 addr=20104080 value=8005b000",
        "S31_MAC_RX_WINDOW_STORE attempt=2 addr=20104080 value=0005b000",
        "S31_MAC_RX_WINDOW_RAW phase=after next=00000000 last=00000000 event=00000000"]
    for i in range(4):
        args=(base+48+i*2216,base+12*(i+1) if i<3 else 0)
        old=struct.pack("<III",0x80000000|(2216<<14)|2216,*args).hex()
        new=struct.pack("<III",(64<<14)|2216,*args).hex() if changed and i==0 else old
        n=int(changed and i==0)
        lines.append(f"S31_MAC_RX_WINDOW_DESC index={i} before={old} after={new}/{new} nonzero=0/{n}")
        for offset in range(0,128,32):
            after="01"+"00"*31 if n and offset==0 else "00"*32
            lines.append(f"S31_MAC_RX_WINDOW_BYTES index={i} offset={offset} before={'00'*32} after={after}")
    n=int(changed)
    lines.append(f"S31_MAC_RX_WINDOW outcome=observed stage=complete evidence={'raw-candidate' if changed else 'no-frame-evidence'} changed_ctrl={n} changed_buffers={n} hold_us=200000 elapsed_us=250000 disabled_verified=1 analog_restored=1 pinned=1")
    return "\n".join(lines)
for changed in (False,True):
    assert "observed" in validate(fixture(changed),base)
def reject(s):
    try: validate(s,base)
    except RuntimeError: return
    raise AssertionError("invalid log accepted")
f=fixture(True)
import re
m=re.search(r"after=([0-9a-f]{24})/([0-9a-f]{24})", f)
assert m
original=bytes.fromhex(m.group(1))
for pair in ((original[:4]+b"\xff"*4+original[8:])*2,
             (struct.pack("<I",(2217<<14)|2216)+original[4:])*2,
             original+bytes([original[0]^1])+original[1:]):
    replacement="after="+pair[:12].hex()+"/"+pair[12:].hex()
    reject(f.replace(m.group(0),replacement,1))
reject(f.replace("changed_ctrl=1","changed_ctrl=0"))
reject(f.replace("elapsed_us=250000","elapsed_us=199999"))
reject(f.replace("disabled_verified=1","disabled_verified=0"))
reject(f.replace("next=00000000","next=ffffffff",1))
reject(f.replace("attempt=1","attempt=2",1))
ls=f.splitlines();ls[2],ls[3]=ls[3],ls[2];reject("\n".join(ls))
reject(f.replace("offset=32","offset=33",1))
print("D65_HOST_PARSER_SYNTHETIC_PASS")
