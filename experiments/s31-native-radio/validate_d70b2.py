#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate native D70-B2 periodic TIMG0 evidence and classify RC_SLOW liveness."""
import argparse
from pathlib import Path
import re
import struct

from validate_d70 import PHASE, PHASES, ROOT, ROOT_TAG, records, _validate_root

TAG = "S31_RX_TIMG0 "
WORD_VECTOR = r"([0-9a-f]{8}(?:/[0-9a-f]{8}){4})"
ACCESS = (3, 0x11, 0x11, 0x921, 0x11)
CONFIG = (0x02209142, 0x70000000, 0x60002000, 0x60002000, 0, 0, 0x11000, 0xffffff98)
CALICFG_INDEX = 6
CALICFG_RDY = 1 << 15
RECORD = re.compile(
    TAG + r"v=1 generation=([1-9][0-9]*) attempt=1 phase=" + PHASE
    + r" ns=([1-9][0-9]*) begin=([1-9][0-9]*) end=([1-9][0-9]*)"
    + r" valid=1 reason=ok live=(unknown|changed) samples=5 raw=" + WORD_VECTOR
    + r" timeout=" + WORD_VECTOR
    + r" access_le=([0-9a-f]{40}(?:/[0-9a-f]{40}){3})"
    + r" config_le=([0-9a-f]{64}/[0-9a-f]{64})"
)


def validate(log, base):
    return _validate(log, base, expected_routes=(0, 0, 0))


def _validate(log, base, *, expected_routes, expected_gates=(4, 4, 4)):
    roots = _validate_root(log, base, expected_routes=expected_routes, expected_gates=expected_gates)
    if roots != ((0x04000000, 0, 0x40000000),) * len(PHASES):
        raise RuntimeError("D70-B2 LP root configuration mismatch")
    rows = records(log, TAG, RECORD)
    if len(rows) != len(PHASES) or any(row is None for _, row in rows):
        raise RuntimeError("D70-B2 requires one valid TIMG0 record in every phase")
    counts_by_phase = {}
    last_end = 0
    for (index, row), (root_index, root) in zip(rows, records(log, ROOT_TAG, ROOT)):
        if index != root_index + 1 or row.group(1, 2, 3) != root.group(1, 2, 3):
            raise RuntimeError("D70-B2 TIMG0 record does not match its root snapshot")
        ns, begin, end = map(int, row.group(3, 4, 5))
        if not last_end < ns <= begin <= end:
            raise RuntimeError("D70-B2 invalid TIMG0 observation interval")
        last_end = end
        raw = tuple(int(word, 16) for word in row[7].split("/"))
        counts = tuple(word >> 7 for word in raw)
        if any(word & 0x7f != 1 for word in raw) or any(not 182 <= n <= 500 for n in counts):
            raise RuntimeError("D70-B2 invalid periodic CALICFG1 result")
        if row[8].split("/") != ["ffffff98"] * 5:
            raise RuntimeError("D70-B2 CALICFG2 timeout or configuration mismatch")
        if any(struct.unpack("<5I", bytes.fromhex(words)) != ACCESS
               for words in row[9].split("/")):
            raise RuntimeError("D70-B2 TIMG0 access mismatch")
        for words in row[10].split("/"):
            config = list(struct.unpack("<8I", bytes.fromhex(words)))
            # S31 CALICFG.RDY is a read-only status, not a configuration field.
            config[CALICFG_INDEX] &= ~CALICFG_RDY
            if tuple(config) != CONFIG:
                raise RuntimeError("D70-B2 TIMG0 configuration mismatch")
        if (row[6] == "changed") != (len(set(counts)) > 1):
            raise RuntimeError("D70-B2 phase liveness disagrees with raw results")
        counts_by_phase[row[2]] = counts
    distinct = {n for counts in counts_by_phase.values() for n in counts}
    return ("LIVE_OBSERVED" if len(distinct) > 1 else "UNKNOWN"), counts_by_phase


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--base", type=lambda value: int(value, 0), required=True)
    args = parser.parse_args()
    try:
        liveness, phases = validate(args.native.read_text(), args.base)
    except (OSError, RuntimeError, ValueError, IndexError) as err:
        parser.exit(1, f"{err}\n")
    for phase, counts in phases.items():
        print(f"D70B2_TIMG0 phase={phase} counts=" + "/".join(map(str, counts)))
    print(f"D70B2_TIMG0_DIAGNOSTIC_PASS RC_SLOW={liveness}")


if __name__ == "__main__":
    main()
