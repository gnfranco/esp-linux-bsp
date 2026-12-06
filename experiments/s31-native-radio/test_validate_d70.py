#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise independent D70-A validation against the legacy fixtures."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import runpy

from test_validate_d68 import base, fixture
from validate_d68 import PHASES
from validate_d70 import validate_native, validate_reference, validate_root


def reject(validate, lines):
    try:
        validate("\n".join(lines))
    except (RuntimeError, ValueError):
        return
    raise AssertionError("invalid D70-A evidence accepted")


def check_routes(validate, lines, tag):
    index = next(i for i, line in enumerate(lines) if line.startswith(tag))
    reject(validate, lines[:index] + lines[index + 1:])
    reject(validate, lines[:index] + [lines[index]] + lines[index:])
    reject(validate, lines[:index - 1] + [lines[index], lines[index - 1]] + lines[index + 1:])
    for old, new in (("valid=1", "valid=0"), ("reason=ok", "reason=guard"),
                     ("raw=00000000", "raw=ffffffff"), ("phase=PRE", "phase=POST_RX"),
                     ("addr=2010f00c", "addr=2010f018")):
        if old in lines[index]:
            reject(validate, lines[:index] + [lines[index].replace(old, new)] + lines[index + 1:])


for changed in (False, True):
    lines = fixture(changed)
    routes = [
        f"S31_RX_LP_ROUTE v=1 generation=1 attempt=1 phase={phase} ns={ns}"
        f" addr=2010f00c valid=1 reason=ok raw={word:08x}"
        for phase, ns, word in zip(PHASES, (1_000_000, 10_000_000, 210_000_000),
                                   (0, 0x1234, 0x1234))
    ]
    baseline = lines[:-4] + [row for pair in zip(lines[-4:-1], routes) for row in pair] + lines[-1:]
    validate = lambda log: validate_native(log, base)
    assert validate("\n".join(baseline)) == (
        (0, 0x1234, 0x1234), "raw-candidate" if changed else "no-frame-evidence"
    )
    check_routes(validate, baseline, "S31_RX_LP_ROUTE ")
    for old, new in (("generation=1", "generation=2"), ("ns=1000000", "ns=1000001")):
        reject(validate, [row.replace(old, new) if row.startswith("S31_RX_LP_ROUTE ") else row
                          for row in baseline])
    for gate in ("00000005", "00000006", "00000007"):
        reject(validate, [row.replace("/00000004/", f"/{gate}/")
                          if row.startswith("S31_RX_PHY_SNAPSHOT ") else row for row in baseline])
    reject(validate, baseline + ["S31_MAC_RX_COEX_VERIFIED edge=set"])
    reject(validate, baseline + ["S31_MAC_RX_COEX outcome=failed attempted=0 restored=0"])

with redirect_stdout(StringIO()):
    ref = runpy.run_path(str(Path(__file__).with_name("d68-c") / "test-validate-reference.py"))
    lines = ref["ok"].replace("/00000004/", "/00000007/").splitlines()
    routes = [
        f"D70_IDF_LP_ROUTE phase={phase} addr=2010f00c begin_us={begin} end_us={end}"
        f" valid=1 raw={word:08x}"
        for phase, begin, end, word in zip(PHASES, (1000, 1100, 201120),
                                            (1010, 1110, 201130), (0, 0x1234, 0x1234))
    ]
    baseline = lines[:1] + [row for pair in zip(lines[1:4], routes) for row in pair] + lines[4:]
    assert validate_reference("\r\n".join(baseline)) == ((0, 0x1234, 0x1234), 2)
    check_routes(validate_reference, baseline, "D70_IDF_LP_ROUTE ")
    for old, new in (("begin_us=1000", "begin_us=1001"), ("end_us=1010", "end_us=1011")):
        reject(validate_reference, [row.replace(old, new) if row.startswith("D70_IDF_LP_ROUTE ")
                                    else row for row in baseline])
    reject(validate_reference, [row.replace("beacons=2", "beacons=0") for row in baseline])
    reject(validate_reference, [row.replace("/00000007/", "/00000004/") for row in baseline])
print("D70A_VALIDATOR_SYNTHETIC_PASS")


lines = fixture(False)
native = lines[:-4]
expected = ((0x04000000, 0, 0x40000000), (0x04800000, 0x200, 0x80000000), (0, 0, 0))
for phase, ns, snapshot, (root, probe, power) in zip(
        PHASES, (1_000_000, 10_000_000, 210_000_000), lines[-4:-1], expected):
    identity = f"v=1 generation=1 attempt=1 phase={phase} ns={ns}"
    native += [
        snapshot,
        f"S31_RX_LP_ROUTE {identity} addr=2010f00c valid=1 reason=ok raw=00000000",
        f"S31_RX_LP_ROOT {identity} valid=1 reason=ok live=unknown "
        f"root={root:08x} probe={probe:08x} power={power:08x}",
    ]
native += lines[-1:]
assert validate_root("\n".join(native), base) == expected
assert validate_native("\n".join(native), base)[0] == (0, 0, 0)
require_root = lambda log: validate_root(log, base)
check_routes(require_root, native, "S31_RX_LP_ROOT ")
for old, new in (("live=unknown", "live=proven"), ("power=40000000", "power=ffffffff"),
                 ("generation=1", "generation=2"), ("ns=1000000", "ns=1000001")):
    reject(require_root, [row.replace(old, new) if row.startswith("S31_RX_LP_ROOT ") else row
                          for row in native])
reject(require_root, [row.replace("raw=00000000", "raw=00000001")
                      if row.startswith("S31_RX_LP_ROUTE ") else row for row in native])
print("D70B_ROOT_VALIDATOR_SYNTHETIC_PASS")
