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


def release_fixture(changed):
    lines = fixture(changed).splitlines()
    return "\n".join([
        "S31_MAC_TX_ISOLATION outcome=observed stage=complete checkpoints=3 pairs=33 pinned=1",
        *lines[:2],
        "S31_MAC_RX_RELEASE_STORE edge=release from=4080ca50 to=4080c850",
        "S31_MAC_RX_RELEASE_VERIFIED edge=release fe=4080c850",
        *lines[2:4],
        "S31_MAC_RX_RELEASE_STORE edge=restore from=4080c850 to=4080ca50",
        "S31_MAC_RX_RELEASE_VERIFIED edge=restore fe=4080ca50",
        *lines[4:],
        "S31_MAC_CLOCK_RESET_REQUIRED generation=1 outcome=observed attempted=2 verified=2 restored=0 cac_changed=1",
    ])


for changed in (False, True):
    assert "observed" in validate(release_fixture(changed), base, release=True)
reject(release_fixture(False))
release_lines = release_fixture(True).splitlines()
reordered = release_lines.copy()
reordered[6], reordered[7] = reordered[7], reordered[6]
for invalid in (
    reordered,
    release_lines[:4] + release_lines[5:],
    release_lines[:-1],
    release_lines[1:],
    [line.replace("to=4080c850", "to=4080c050") for line in release_lines],
    [line.replace("analog_restored=1", "analog_restored=0") for line in release_lines],
):
    try:
        validate("\n".join(invalid), base, release=True)
    except RuntimeError:
        continue
    raise AssertionError("invalid D66 log accepted")
print("D66_HOST_PARSER_SYNTHETIC_PASS")


def sniffer_fixture(changed):
    lines = release_fixture(changed).splitlines()
    install = [
        "S31_MAC_RX_SNIFFER_STORE attempt=1 addr=201040e4 from=0001e7c0 to=0003e7c0",
        "S31_MAC_RX_SNIFFER_VERIFIED attempt=1 addr=201040e4 pair=0003e7c0/0003e7c0",
        "S31_MAC_RX_SNIFFER_STORE attempt=2 addr=201040e4 from=0003e7c0 to=0003e6c0",
        "S31_MAC_RX_SNIFFER_VERIFIED attempt=2 addr=201040e4 pair=0003e6c0/0003e6c0",
        "S31_MAC_RX_SNIFFER_STORE attempt=3 addr=201040e4 from=0003e6c0 to=0003e440",
        "S31_MAC_RX_SNIFFER_VERIFIED attempt=3 addr=201040e4 pair=0003e440/0003e440",
    ]
    restore = [
        "S31_MAC_RX_SNIFFER_STORE attempt=4 addr=201040e4 from=0003e440 to=0003e6c0",
        "S31_MAC_RX_SNIFFER_VERIFIED attempt=4 addr=201040e4 pair=0003e6c0/0003e6c0",
        "S31_MAC_RX_SNIFFER_STORE attempt=5 addr=201040e4 from=0003e6c0 to=0003e7c0",
        "S31_MAC_RX_SNIFFER_VERIFIED attempt=5 addr=201040e4 pair=0003e7c0/0003e7c0",
        "S31_MAC_RX_SNIFFER_STORE attempt=6 addr=201040e4 from=0003e7c0 to=0001e7c0",
        "S31_MAC_RX_SNIFFER_VERIFIED attempt=6 addr=201040e4 pair=0001e7c0/0001e7c0",
    ]
    return [*lines[:3], *install, *lines[3:9], *restore, *lines[9:]]


def reject_profile(lines, **profile):
    try:
        validate("\n".join(lines), base, **profile)
    except RuntimeError:
        return
    raise AssertionError("invalid log accepted")


for changed, evidence in ((False, "no-frame-evidence"), (True, "raw-candidate")):
    sniffer_lines = sniffer_fixture(changed)
    assert evidence in validate("\n".join(sniffer_lines), base, sniffer=True)
    reject_profile(sniffer_lines, release=True)
    reject_profile(release_fixture(changed).splitlines(), sniffer=True)
    edges = [i for i, line in enumerate(sniffer_lines) if line.startswith("S31_MAC_RX_SNIFFER_")]
    for index in edges:
        reject_profile(sniffer_lines[:index] + sniffer_lines[index + 1:], sniffer=True)
        invalid = sniffer_lines.copy()
        invalid[index] = invalid[index].replace("201040e4", "20104c40")
        reject_profile(invalid, sniffer=True)
        invalid = sniffer_lines.copy()
        invalid[index], invalid[index + 1] = invalid[index + 1], invalid[index]
        reject_profile(invalid, sniffer=True)
    invalid = [line.replace("to=0001e7c0", "to=0001e7cf") for line in sniffer_lines]
    reject_profile(invalid, sniffer=True)
    invalid = [line.replace("pair=0001e7c0/0001e7c0", "pair=0001e7c0/0001e7cf")
               for line in sniffer_lines]
    reject_profile(invalid, sniffer=True)
print("D67_HOST_PARSER_SYNTHETIC_PASS")
