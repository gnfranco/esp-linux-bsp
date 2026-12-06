#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
from test_validate_d68 import base, fixture as d68_fixture
from validate_d69 import COEX_EDGE, COEX_OUTCOME, validate

SET = COEX_EDGE + "edge=set addr=2010f018 from=00000004 to=00000006 ns=5000000 ctrl=0005b000"
RESTORE = COEX_EDGE + "edge=restore addr=2010f018 from=00000006 to=00000004 ns=211000000 ctrl=0005b000"
OUTCOME = COEX_OUTCOME + "outcome=verified attempted=1 restored=1"


def fixture(changed):
    result = []
    for line in d68_fixture(changed):
        if "S31_MAC_RX_WINDOW_STORE attempt=1" in line:
            result.append(SET)
        if "S31_MAC_RX_RELEASE_STORE edge=restore" in line:
            result.append(RESTORE)
        if "S31_MAC_RX_WINDOW outcome=" in line:
            result.append(OUTCOME)
        if " phase=POST_" in line:
            line = line.replace("/00000004/", "/00000006/")
        result.append(line)
    return result


def reject(lines):
    try:
        validate("\n".join(lines), base)
    except RuntimeError:
        return
    raise AssertionError("invalid D69 capture accepted")


for changed, evidence in ((False, "no-frame-evidence"), (True, "raw-candidate")):
    lines = fixture(changed)
    assert validate("\n".join(lines), base) == evidence
    for event in (SET, RESTORE, OUTCOME):
        reject([line for line in lines if line != event])
        reject([*lines, event])
    for old, new in (
        ("to=00000006", "to=00000007"),
        ("from=00000006", "from=00000004"),
        ("to=00000004", "to=00000005"),
        ("addr=2010f018", "addr=2010f01c"),
        ("ns=5000000 ", "ns=10000000 "),
        ("ns=211000000 ", "ns=209000000 "),
        ("ctrl=0005b000", "ctrl=8005b000"),
        ("outcome=verified attempted=1", "outcome=fail-stop attempted=1"),
        ("restored=1", "restored=0"),
    ):
        reject([line.replace(old, new) if line.startswith((COEX_EDGE, COEX_OUTCOME)) else line
                for line in lines])
    for phase in ("PRE", "POST_RX", "POST_WINDOW"):
        for old, new in (("/00000006/", "/00000004/"), ("ffffffff", "fffffffe"),
                         ("/00000004/", "/00000006/")):
            if not any(f"phase={phase} " in line and old in line for line in lines):
                continue
            reject([line.replace(old, new, 1) if f"phase={phase} " in line else line
                    for line in lines])
    for event, adjacent in ((SET, 1), (RESTORE, -1), (OUTCOME, 1)):
        reordered = lines.copy()
        index = reordered.index(event)
        reordered[index], reordered[index + adjacent] = reordered[index + adjacent], reordered[index]
        reject(reordered)
print("D69_HOST_PARSER_SYNTHETIC_PASS")
