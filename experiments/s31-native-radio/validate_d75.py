#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate D75's exact RX transaction, not native frame validity."""
import argparse
from pathlib import Path
import re
import struct

from validate_d65 import validate as validate_d67
from validate_d68 import RECORD as PHY, TAG as PHY_TAG
from validate_d70 import NATIVE, NATIVE_TAG, ROOT, ROOT_TAG, records
from validate_d70b2 import RECORD as TIMG, TAG as TIMG_TAG, ACCESS, CONFIG, CALICFG_INDEX, CALICFG_RDY
from validate_d71 import EDGE as ROUTE, EDGE_TAG as ROUTE_TAG, PAIR, PAIR_TAG, RESULT, RESULT_TAG, IDENTITY, NS
from validate_d72 import EDGE as POWER, EDGE_TAG as POWER_TAG, PAIR as POWER_PAIR, PAIR_TAG as POWER_PAIR_TAG, gate_evidence
from validate_d73 import EDGE as COEX, EDGE_TAG as COEX_TAG, PAIR as COEX_PAIR, PAIR_TAG as COEX_PAIR_TAG, ADMISSION, ADMISSION_TAG, MMC_LATENCY

EDGE_TAG = "S31_D75_EDGE "
ENABLE_TAG = "S31_D75_ENABLE "
BB_TAG = "S31_D75_MPDU_BB "
MPDU_TAG = "S31_D75_MPDU "
DONE_TAG = "S31_D75_RESULT "
WORD_PAIR = r"([0-9a-f]{8}/[0-9a-f]{8})"
EDGE = re.compile(EDGE_TAG + IDENTITY + r"phase=(SET|DISABLE|RESTORE) addr=([0-9a-f]{8})"
                  + r" begin=" + NS + r" store=" + NS + r" end=" + NS
                  + r" before=" + WORD_PAIR + r" before_at=" + NS
                  + r" after=" + WORD_PAIR + r" after_at=" + NS + r" verified=1")
ENABLE = re.compile(ENABLE_TAG + IDENTITY + r"addr=20104080 store=" + NS
                    + r" pair=" + WORD_PAIR + r" pair_at=" + NS)
BB = re.compile(BB_TAG + IDENTITY + r"addr=20109c18 before=" + WORD_PAIR
                + r" before_at=([0-9]+) after=" + WORD_PAIR + r" after_at=([0-9]+)")
MPDU = re.compile(MPDU_TAG + IDENTITY + r"phase=POST_WINDOW addr=2010430c begin=" + NS
                  + r" end=([0-9]+) cutoff=" + NS
                  + r" attempted=1 read=([01]) valid=([01]) word=([0-9a-f]{8}) low16=([0-9a-f]{4})"
                  + r" local_ns=" + NS + r" session_ms=" + NS
                  + r" pre_guard=([01]) post_guard=([01]) reason=(ok|reserve)")
DONE = re.compile(DONE_TAG + IDENTITY + r"outcome=diagnostic-pass stage=complete first_failure=none"
                  + r" mpdu_valid=([01]) rx=unvalidated bad_pair=00000000/00000000 bad_at=0"
                  + r" window_begin=" + NS + r" deadline=" + NS + r" inverse_cutoff=" + NS
                  + r" lease_deadline_ms=" + NS + r" d73_inverse=" + NS + r" d72_inverse=" + NS
                  + r" d71_inverse=" + NS + r" fe_inverse=" + NS + r" reset_required=1")

def require(ok, msg):
    if not ok:
        raise RuntimeError("D75 " + msg)

def get(log, tag, pattern, count):
    rows = records(log, tag, pattern)
    require(len(rows) == count and all(row for _, row in rows), "invalid " + tag.strip())
    return rows

def one(log, tag, pattern):
    return get(log, tag, pattern, 1)[0]

def pair_words(row):
    require(row[6] == row[7], "unstable route pair")
    return struct.unpack("<9I", bytes.fromhex(row[6]))

def validate(log, base, *, capacity_1700=False, active_ctrl="8005b000"):
    log = "\n".join(line for line in log.splitlines() if not MMC_LATENCY.fullmatch(line))
    require("S31_D74_" not in log and "S31_MAC_RX_COEX" not in log, "mixed profile")
    summary = validate_d67(log, base, sniffer=True, capacity_1700=capacity_1700, active_ctrl=active_ctrl)
    require(log.count("S31_D75_") == 7, "unexpected or missing D75 records")
    edges = get(log, EDGE_TAG, EDGE, 3)
    ei, enable = one(log, ENABLE_TAG, ENABLE)
    require(enable[3] == f"{active_ctrl}/{active_ctrl}", "exact paired enable")
    bi, bb = one(log, BB_TAG, BB)
    mi, mpdu = one(log, MPDU_TAG, MPDU)
    di, done = one(log, DONE_TAG, DONE)
    require([row[2] for _, row in edges] == ["SET", "DISABLE", "RESTORE"], "edge order")
    require([edges[0][0], ei, edges[1][0], edges[2][0], bi, di] ==
            list(range(edges[0][0], edges[0][0] + 6)), "deferred edge placement")
    gen = done[1]
    require(all(row[1] == gen for _, row in edges) and all(row[1] == gen for row in (enable, bb, mpdu)),
            "D75 lease identity")
    stamps = []
    for (_, row), (addr, old, new) in zip(edges, (
            ("20109c18", "00000000", "00000002"),
            ("20104080", active_ctrl, "0005b000"),
            ("20109c18", "00000002", "00000000"))):
        require(row[3] == addr and row[7] == old + "/" + old and row[9] == new + "/" + new,
                "exact paired endpoints")
        begin, store, end, before, after = map(int, row.group(4, 5, 6, 8, 10))
        require(begin <= before <= store <= after <= end and begin < end, "edge chronology")
        stamps.append((begin, store, end))
    (sb, ss, se), (db, ds, de), (rb, rs, re_) = stamps
    en, en_pair = map(int, enable.group(2, 4))
    window_begin, deadline, inverse, lease_ms, coex_inv, power_inv, route_inv, fe_inv = map(int, done.groups()[2:])
    require(deadline - window_begin <= 4_000_000_000 and window_begin < sb
            and se - sb < 350_000_000 and se <= en <= en_pair < db
            and de <= rb < re_ < inverse and inverse - db == 500_000_000
            and re_ <= coex_inv < power_inv < route_inv < fe_inv < deadline and lease_ms > 0,
            "window, SET or inverse deadline")
    # Validate exactly one PRE snapshot (D75 deliberately omits redundant live snapshots).
    pi, phy = one(log, PHY_TAG, PHY)
    ni, route = one(log, NATIVE_TAG, NATIVE)
    ri, root = one(log, ROOT_TAG, ROOT)
    ti, timg = one(log, TIMG_TAG, TIMG)
    require(mi == ti + 2 and [pi, ni, ri, ti] == list(range(pi, pi + 4))
            and di < pi, "PRE placement")
    require(all(row.group(1, 2, 3) == (gen, "PRE", phy[3]) for row in (phy, route, root, timg)),
            "PRE identity")
    raw = tuple(int(w, 16) for w in phy[4].split("/"))
    require(all(w != 0xffffffff for i, w in enumerate(raw) if i not in (3, 4))
            and raw[10:12] == (4, 0x66660000) and route[4] == "00000000"
            and root.group(4, 5, 6) == ("04000000", "00000000", "40000000"), "PRE vector")
    tns, tb, te = map(int, timg.group(3, 4, 5))
    require(window_begin <= tns <= tb <= te < sb and timg[6] == "changed", "PRE TIMG0 timing")
    cal = tuple(int(w, 16) for w in timg[7].split("/"))
    counts = tuple(w >> 7 for w in cal)
    require(all(w & 0x7f == 1 for w in cal) and all(182 <= n <= 500 for n in counts)
            and len(set(counts)) > 1 and timg[8].split("/") == ["ffffff98"] * 5, "PRE RC_SLOW")
    require(all(struct.unpack("<5I", bytes.fromhex(w)) == ACCESS for w in timg[9].split("/")), "PRE access")
    for w in timg[10].split("/"):
        config = list(struct.unpack("<8I", bytes.fromhex(w)))
        config[CALICFG_INDEX] &= ~CALICFG_RDY
        require(tuple(config) == CONFIG, "PRE configuration")
    r_edges = get(log, ROUTE_TAG, ROUTE, 2)
    pairs = get(log, PAIR_TAG, PAIR, 5)
    _, result = one(log, RESULT_TAG, RESULT)
    require(all(row[1] == gen for _, row in r_edges + pairs) and result[1] == gen,
            "route identity")
    require([row[2] for _, row in r_edges] == ["SET", "RESTORE"] and
            [idx for idx, _ in pairs] == [r_edges[0][0]+1, r_edges[0][0]+2,
                                          r_edges[1][0]+1, r_edges[1][0]+2, ti+1], "route placement")
    baseline = (1, 4, 4, 0x66660000, 0x0005b000, 0x04000000, 0, 0x40000000, 0x4080c850)
    for (_, row), (phase, side, expected_route, fe) in zip(pairs, (
            ("SET", "before", 0, 0x4080c850), ("SET", "after", 1, 0x4080c850),
            ("RESTORE", "before", 1, 0x4080c850), ("RESTORE", "after", 0, 0x4080c850),
            ("PRE", "sample", 0, 0x4080ca50))):
        require(row.group(2, 3) == (phase, side) and pair_words(row) ==
                (expected_route, *baseline[1:8], fe), "route endpoint or isolation")
    for (_, edge), (_, before), (_, after) in zip(r_edges, pairs[0:4:2], pairs[1:4:2]):
        begin, store, end = map(int, edge.group(3, 4, 5))
        require(begin <= int(before[4]) < int(before[5]) <= store <= int(after[4]) <
                int(after[5]) <= end, "route pair time")
    power, _ = gate_evidence(log, POWER, POWER_PAIR, POWER_TAG, POWER_PAIR_TAG, gen,
                            baseline, (4, 5, 5, 4))
    coex, _ = gate_evidence(log, COEX, COEX_PAIR, COEX_TAG, COEX_PAIR_TAG, gen,
                           (1, 5, *baseline[2:]), (5, 7, 7, 5))
    _, admission = one(log, ADMISSION_TAG, ADMISSION)
    require(int(admission[1]) > 2_676_000 and int(admission[2]) > 2676 and
            log.count("S31_D73_") == 7 and log.count("S31_D72_") == 6 and
            log.count("S31_D71_") == 8, "admission or route evidence count")
    fe_release, rx_start, disabled, fe_inverse = map(int, result.group(2, 3, 4, 5))
    require(te <= int(pairs[-1][1][4]) < int(pairs[-1][1][5]) <= fe_release
            <= int(r_edges[0][1][3]) < int(r_edges[0][1][5]) <= int(power[0][1][3])
            < int(power[0][1][5]) <= int(coex[0][1][3]) < int(coex[0][1][5])
            <= sb and en <= rx_start <= en_pair and db > rx_start + 200_000_000
            and disabled == de and re_ <= int(coex[1][1][3])
            < int(coex[1][1][5]) <= int(power[1][1][3])
            < int(power[1][1][5]) <= int(r_edges[1][1][3])
            < int(r_edges[1][1][5]) <= fe_inverse == fe_inv, "route/BB/MAC chronology")
    require([coex_inv, power_inv, route_inv] ==
            [int(coex[1][1][4]), int(power[1][1][4]), int(r_edges[1][1][4])],
            "reported inverse stores")
    require(int(mpdu[2]) >= rx_start + 200_000_000 and int(mpdu[2]) < db
            and int(mpdu[4]) - int(mpdu[2]) == 125_000_000
            and int(mpdu[2]) + int(mpdu[9]) == deadline,
            "optional observation timing")
    require(mpdu[6] == done[2], "observer summary")
    word, low = int(mpdu[7], 16), int(mpdu[8], 16)
    if mpdu[6] == "1":
        require(mpdu.group(5, 11, 12, 13) == ("1", "1", "1", "ok") and
                word != 0xffffffff and word & 0xffff == low and int(mpdu[9]) > 1_625_000_000
                and int(mpdu[10]) > 1625 and
                bb[2] == bb[4] == "00000002/00000002" and
                int(mpdu[2]) <= int(bb[3]) <= int(bb[5]) <= int(mpdu[3]) < int(mpdu[4])
                and int(mpdu[3]) < db, "guarded MPDU or BB witness")
        stats = "NONZERO" if low else "ZERO"
    else:
        require(mpdu.group(3, 5, 11, 12, 13) == ("0", "0", "0", "0", "reserve")
                and (int(mpdu[9]) <= 1_625_000_000 or int(mpdu[10]) <= 1625)
                and word == low == 0 and bb.group(2, 3, 4, 5) ==
                ("00000000/00000000", "0", "00000000/00000000", "0"), "unqualified observer refusal")
        stats = "UNAVAILABLE"
        low = None
    evidence = re.search(r" evidence=(no-frame-evidence|raw-candidate) ", summary)[1]
    return counts, stats, low, evidence

def report(result):
    counts, stats, low, evidence = result
    print("D75_TIMG0_PRE counts=" + "/".join(map(str, counts)))
    print(f"D75_BB_RX_MODE_DIAGNOSTIC_PASS BB=0/2/0 MPDU={stats} low16={low if low is not None else 'unavailable'} DMA={evidence} LOCK_UNKNOWN RX=UNVALIDATED")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--base", type=lambda val: int(val, 0), required=True)
    args = parser.parse_args()
    try:
        report(validate(args.native.read_text(), args.base))
    except (OSError, RuntimeError, ValueError, IndexError, TypeError) as err:
        parser.exit(1, f"{err}\n")
