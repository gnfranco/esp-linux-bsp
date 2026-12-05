#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Independent finite D65 log verifier; no pointer following or frame claim."""
import re
import struct

def validate(log, base):
    def require(ok, message):
        if not ok:
            raise RuntimeError("D65 " + message)
    def records(tag, pattern):
        selected = [line[line.index(tag):] for line in log.splitlines() if tag in line]
        matched = [re.fullmatch(pattern, line) for line in selected]
        require(all(matched), "malformed " + tag)
        return matched
    active = records("S31_MAC_RX_WINDOW_ACTIVE ", r"S31_MAC_RX_WINDOW_ACTIVE fe=4080ca50 pa=01017e00/00040000 clk1=001be7ff")
    stores = records("S31_MAC_RX_WINDOW_STORE ", r"S31_MAC_RX_WINDOW_STORE attempt=([12]) addr=20104080 value=([0-9a-f]{8})")
    raw = records("S31_MAC_RX_WINDOW_RAW ", r"S31_MAC_RX_WINDOW_RAW phase=(before|after) next=([0-9a-f]{8}) last=([0-9a-f]{8}) event=([0-9a-f]{8})")
    desc = records("S31_MAC_RX_WINDOW_DESC ", r"S31_MAC_RX_WINDOW_DESC index=([0-3]) before=([0-9a-f]{24}) after=([0-9a-f]{24})/([0-9a-f]{24}) nonzero=([0-9]+)/([0-9]+)")
    data = records("S31_MAC_RX_WINDOW_BYTES ", r"S31_MAC_RX_WINDOW_BYTES index=([0-3]) offset=([0-9]+) before=([0-9a-f]{64}) after=([0-9a-f]{64})")
    summary = records("S31_MAC_RX_WINDOW outcome=", r"S31_MAC_RX_WINDOW outcome=observed stage=complete evidence=(no-frame-evidence|raw-candidate) changed_ctrl=([0-4]) changed_buffers=([0-4]) hold_us=200000 elapsed_us=([0-9]+) disabled_verified=1 analog_restored=1 pinned=1")
    require(len(active)==1 and len(stores)==2 and len(raw)==2 and len(summary)==1, "checkpoint counts")
    require([m.groups() for m in stores]==[("1","8005b000"),("2","0005b000")], "CTRL store order")
    require([m.group(1) for m in raw]==["before","after"] and all("ffffffff" not in m.groups()[1:] for m in raw), "raw cursors/events")
    require([m.group(1) for m in desc]==list("0123"), "four fixed descriptor rows")
    require([(int(m.group(1)),int(m.group(2))) for m in data]==[(i,o) for i in range(4) for o in range(0,128,32)], "bounded data rows in order")
    changed_ctrl=changed_buffers=0
    for i,m in enumerate(desc):
        old=bytes.fromhex(m.group(2)); new=bytes.fromhex(m.group(3))
        require(m.group(3)==m.group(4), "post snapshot descriptor mismatch")
        expected=(0x80000000 | (2216<<14) | 2216, base+48+i*2216, base+(i+1)*12 if i<3 else 0)
        require(struct.unpack("<III",old)==expected, "initial fixed descriptor")
        control,buffer,nxt=struct.unpack("<III",new)
        require(buffer==expected[1] and nxt==expected[2] and control&0x3fff==2216 and (control>>14)&0x3fff<=2216, "post descriptor geometry")
        changed_ctrl += old[:4]!=new[:4]
        before=b"".join(bytes.fromhex(r.group(3)) for r in data[4*i:4*i+4])
        after=b"".join(bytes.fromhex(r.group(4)) for r in data[4*i:4*i+4])
        require((sum(bool(x) for x in before),sum(bool(x) for x in after))==(int(m.group(5)),int(m.group(6))), "buffer nonzero counts")
        changed_buffers += before!=after
    m=summary[0]
    require((int(m.group(2)),int(m.group(3)))==(changed_ctrl,changed_buffers), "summary count")
    require(m.group(1)==("raw-candidate" if changed_ctrl or changed_buffers else "no-frame-evidence"), "evidence class")
    require(200000<=int(m.group(4))<4000000, "bounded dwell")
    ordered=[raw[0],active[0],stores[0],stores[1],raw[1],desc[0],desc[-1],data[-1],m]
    require(all(log.index(a.group(0))<log.index(b.group(0)) for a,b in zip(ordered,ordered[1:])), "transition order")
    return m.group(0)
