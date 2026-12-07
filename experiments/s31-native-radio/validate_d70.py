#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate and compare D70-A route words and report frame evidence independently."""
import argparse
import importlib.util
from pathlib import Path
import re

from validate_d68 import PHASES, RECORD, TAG, validate as validate_d68

NATIVE_TAG = "S31_RX_LP_ROUTE "
ROOT_TAG = "S31_RX_LP_ROOT "
REFERENCE_TAG = "D70_IDF_LP_ROUTE "
TAIL = r" addr=2010f00c valid=1 reason=ok raw=([0-9a-f]{8})"
PHASE = r"(PRE|POST_RX|POST_WINDOW)"
NATIVE = re.compile(
    NATIVE_TAG + r"v=1 generation=([1-9][0-9]*) attempt=1 phase=" + PHASE
    + r" ns=([1-9][0-9]*)" + TAIL
)
ROOT = re.compile(
    ROOT_TAG + r"v=1 generation=([1-9][0-9]*) attempt=1 phase=" + PHASE
    + r" ns=([1-9][0-9]*) valid=1 reason=ok live=unknown"
    + r" root=([0-9a-f]{8}) probe=([0-9a-f]{8}) power=([0-9a-f]{8})"
)
REFERENCE = re.compile(
    REFERENCE_TAG + r"phase=" + PHASE + r" addr=2010f00c begin_us=(\d+) end_us=(\d+)"
    + r" valid=1 raw=([0-9a-f]{8})"
)
spec = importlib.util.spec_from_file_location(
    "d68c_reference", Path(__file__).with_name("d68-c") / "validate-reference.py"
)
d68c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d68c)


def records(log, tag, pattern):
    return [(index, pattern.fullmatch(line[line.index(tag):]))
            for index, line in enumerate(log.splitlines()) if tag in line]


def route_words(routes, snapshots, identity):
    if len(routes) != len(PHASES) or any(row is None for _, row in routes):
        raise RuntimeError("D70-A missing or invalid LP route record")
    words = []
    for (index, route), (snap_index, snapshot) in zip(routes, snapshots):
        if index != snap_index + 1 or identity(route) != identity(snapshot):
            raise RuntimeError("D70-A LP route record does not match its snapshot")
        word = int(route[4], 16)
        if word == 0xffffffff:
            raise RuntimeError("D70-A invalid all-ones LP route")
        words.append(word)
    return tuple(words)


def validate_native(log, base):
    return _validate_native(log, base, expected_gates=(4, 4, 4))


def _validate_native(log, base, *, expected_gates):
    if "S31_MAC_RX_COEX" in log:
        raise RuntimeError("D70-A forbids D69 COEX evidence")
    summary = validate_d68(log, base)
    snapshots = records(log, TAG, RECORD)
    if tuple(int(row[4].split("/")[10], 16) for _, row in snapshots) != expected_gates:
        if expected_gates == (4, 4, 4):
            raise RuntimeError("D70-A LPCON gate word must remain 0x4")
        raise RuntimeError("Unexpected native LPCON gate endpoints")
    words = route_words(records(log, NATIVE_TAG, NATIVE), snapshots,
                        lambda row: row.group(1, 2, 3))
    return words, re.search(r" evidence=(no-frame-evidence|raw-candidate) ", summary)[1]


def validate_root(log, base):
    return _validate_root(log, base, expected_routes=(0, 0, 0))


def _validate_root(log, base, *, expected_routes, expected_gates=(4, 4, 4)):
    routes, _ = _validate_native(log, base, expected_gates=expected_gates)
    if routes != expected_routes:
        raise RuntimeError("Unexpected native route endpoints")
    roots = records(log, ROOT_TAG, ROOT)
    if len(roots) != len(PHASES) or any(row is None for _, row in roots):
        raise RuntimeError("D70-B missing or invalid LP root record")
    words = []
    for (index, root), (route_index, route) in zip(roots, records(log, NATIVE_TAG, NATIVE)):
        if index != route_index + 1 or root.group(1, 2, 3) != route.group(1, 2, 3):
            raise RuntimeError("D70-B LP root record does not match its route")
        sample = tuple(int(word, 16) for word in root.group(4, 5, 6))
        if 0xffffffff in sample:
            raise RuntimeError("D70-B invalid all-ones LP root word")
        words.append(sample)
    return tuple(words)


def validate_reference(log):
    evidence = d68c.validate(log)
    snapshots = [(index, d68c.SNAP.fullmatch(line))
                 for index, line in enumerate(log.splitlines()) if line.startswith("D68C v1 ")]
    if len(snapshots) != len(PHASES) or any(row is None for _, row in snapshots):
        raise RuntimeError("D70-A ambiguous reference snapshot records")
    if any(int(row[7].split("/")[10], 16) != 7 for _, row in snapshots):
        raise RuntimeError("D70-A reference LPCON gate word must be 0x7")
    words = route_words(records(log, REFERENCE_TAG, REFERENCE), snapshots,
                        lambda row: row.group(1, 2, 3))
    return words, evidence["beacons"]


def report_words(label, words):
    for phase, word in zip(PHASES, words):
        print(f"D70A_{label} phase={phase} raw={word:08x} "
              f"selector=0x{word & 0xf:x} divider={(word >> 4) & 0xfff}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--base", type=lambda value: int(value, 0), help="native DMA base")
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--root", action="store_true", help="require D70-B native root observations")
    args = parser.parse_args()
    if not (args.native or args.reference) or (args.native is None) != (args.base is None):
        parser.error("supply --native with --base, --reference, or both")
    if args.root and args.native is None:
        parser.error("--root requires --native")
    try:
        if args.native:
            log = args.native.read_text()
            native, evidence = validate_native(log, args.base)
            if args.root:
                for phase, (root, probe, power) in zip(PHASES, validate_root(log, args.base)):
                    print(f"D70B_ROOT_CONFIG phase={phase} slow_sel={(root >> 23) & 7} "
                          f"sosc_probe_en={(probe >> 9) & 1} osc_pd_policy={power >> 31} "
                          "live=unknown")
            report_words("NATIVE_ROUTE", native)
            print(f"D70A_NATIVE_FRAME_EVIDENCE {evidence}")
        if args.reference:
            reference, beacons = validate_reference(args.reference.read_text())
            report_words("REFERENCE_ROUTE", reference)
            print(f"D70A_REFERENCE_FRAME_EVIDENCE verified-beacons={beacons}")
        if args.native and args.reference:
            for phase, native_word, reference_word in zip(PHASES, native, reference):
                result = "equal" if native_word == reference_word else "different"
                print(f"D70A_DIFFERENTIAL phase={phase} raw={result}")
    except (OSError, RuntimeError, ValueError, IndexError) as err:
        parser.exit(1, f"{err}\n")


if __name__ == "__main__":
    main()
