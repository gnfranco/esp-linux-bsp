#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify finite D65 through D67 window records using fixed geometry."""
import re
import struct

def validate(log, base, *, release=False, sniffer=False, capacity_1700=False, active_ctrl="8005b000"):
    profile = "D67" if sniffer else "D66" if release else "D65"
    capacity = 1700 if capacity_1700 else 2216
    release = release or sniffer
    def require(ok, message):
        if not ok:
            raise RuntimeError(profile + " " + message)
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
    require([m.groups() for m in stores]==[("1",active_ctrl),("2","0005b000")], "CTRL store order")
    require([m.group(1) for m in raw]==["before","after"] and all("ffffffff" not in m.groups()[1:] for m in raw), "raw cursors/events")
    require([m.group(1) for m in desc]==list("0123"), "four fixed descriptor rows")
    require([(int(m.group(1)),int(m.group(2))) for m in data]==[(i,o) for i in range(4) for o in range(0,128,32)], "bounded data rows in order")
    changed_ctrl=changed_buffers=0
    for i,m in enumerate(desc):
        old=bytes.fromhex(m.group(2)); new=bytes.fromhex(m.group(3))
        require(m.group(3)==m.group(4), "post snapshot descriptor mismatch")
        expected=(0x80000000 | (capacity<<14) | capacity, base+48+i*2216, base+(i+1)*12 if i<3 else 0)
        require(struct.unpack("<III",old)==expected, "initial fixed descriptor")
        control,buffer,nxt=struct.unpack("<III",new)
        require(buffer==expected[1] and nxt==expected[2] and control&0x3fff==capacity and (control>>14)&0x3fff<=capacity, "post descriptor geometry")
        changed_ctrl += old[:4]!=new[:4]
        before=b"".join(bytes.fromhex(r.group(3)) for r in data[4*i:4*i+4])
        after=b"".join(bytes.fromhex(r.group(4)) for r in data[4*i:4*i+4])
        require((sum(bool(x) for x in before),sum(bool(x) for x in after))==(int(m.group(5)),int(m.group(6))), "buffer nonzero counts")
        changed_buffers += before!=after
    m=summary[0]
    require((int(m.group(2)),int(m.group(3)))==(changed_ctrl,changed_buffers), "summary count")
    require(m.group(1)==("raw-candidate" if changed_ctrl or changed_buffers else "no-frame-evidence"), "evidence class")
    require(200000<=int(m.group(4))<4000000, "bounded dwell")
    fe_stores = records("S31_MAC_RX_RELEASE_STORE ", r"S31_MAC_RX_RELEASE_STORE edge=(release|restore) from=([0-9a-f]{8}) to=([0-9a-f]{8})")
    fe_verified = records("S31_MAC_RX_RELEASE_VERIFIED ", r"S31_MAC_RX_RELEASE_VERIFIED edge=(release|restore) fe=([0-9a-f]{8})")
    ordered = [raw[0], active[0], stores[0], stores[1], raw[1], desc[0], desc[-1], data[-1], m]
    if release:
        require([r.groups() for r in fe_stores] == [
            ("release", "4080ca50", "4080c850"), ("restore", "4080c850", "4080ca50")
        ], "FE store words")
        require([r.groups() for r in fe_verified] == [
            ("release", "4080c850"), ("restore", "4080ca50")
        ], "FE readbacks")
        inventory = records("S31_MAC_TX_ISOLATION outcome=",
                            r"S31_MAC_TX_ISOLATION outcome=observed stage=complete checkpoints=3 pairs=33 pinned=1")
        reset = records("S31_MAC_CLOCK_RESET_REQUIRED ",
                        r"S31_MAC_CLOCK_RESET_REQUIRED generation=[0-9]+ outcome=observed attempted=2 verified=2 restored=0 cac_changed=1")
        require(len(inventory) == len(reset) == 1, "inventory and reset checkpoints")
        ordered = [inventory[0], *ordered[:2], fe_stores[0], fe_verified[0],
                   *ordered[2:4], fe_stores[1], fe_verified[1], *ordered[4:], reset[0]]
    else:
        require(not fe_stores and not fe_verified, "unexpected FE release")
    policy_stores = records(
        "S31_MAC_RX_SNIFFER_STORE ",
        r"S31_MAC_RX_SNIFFER_STORE attempt=([1-6]) addr=201040e4 from=([0-9a-f]{8}) to=([0-9a-f]{8})",
    )
    policy_pairs = records(
        "S31_MAC_RX_SNIFFER_VERIFIED ",
        r"S31_MAC_RX_SNIFFER_VERIFIED attempt=([1-6]) addr=201040e4 pair=([0-9a-f]{8})/([0-9a-f]{8})",
    )
    if sniffer:
        words = ("0001e7c0", "0003e7c0", "0003e6c0", "0003e440", "0003e6c0", "0003e7c0", "0001e7c0")
        require([r.groups() for r in policy_stores] == [
            (str(i), old, new) for i, (old, new) in enumerate(zip(words, words[1:]), 1)
        ], "policy store words")
        require([r.groups() for r in policy_pairs] == [
            (str(i), word, word) for i, word in enumerate(words[1:], 1)
        ], "policy readbacks")
        edges = [record for pair in zip(policy_stores, policy_pairs) for record in pair]
        install_at = ordered.index(fe_stores[0])
        restore_at = ordered.index(fe_verified[1]) + 1
        ordered[restore_at:restore_at] = edges[6:]
        ordered[install_at:install_at] = edges[:6]
    else:
        require(not policy_stores and not policy_pairs, "unexpected sniffer policy")
    require(all(log.index(a.group(0))<log.index(b.group(0)) for a,b in zip(ordered,ordered[1:])), "transition order")
    return m.group(0)
