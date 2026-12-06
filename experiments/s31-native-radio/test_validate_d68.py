#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
from test_validate_d65 import base, sniffer_fixture
from validate_d68 import PHASES, validate


def fixture(changed):
    d67 = sniffer_fixture(changed)
    raw = "/".join(f"{word:08x}" for word in [0] * 3 + [0xffffffff] * 2 + [0] * 5 + [4, 0, 1 << 25] + [0] * 4)
    phases = [
        f"S31_RX_PHY_SNAPSHOT v=1 generation=1 attempt=1 phase={phase} ns={ns}"
        f" valid=1ffff reason=ok lock=LOCK_UNKNOWN raw={raw}"
        for phase, ns in zip(PHASES, (1_000_000, 10_000_000, 210_000_000))
    ]
    return [*d67[:-1], *phases, d67[-1]]


def reject(lines):
    try:
        validate("\n".join(lines), base)
    except RuntimeError:
        return
    raise AssertionError("invalid D68 capture accepted")


for changed in (False, True):
    lines = fixture(changed)
    assert "observed" in validate("\n".join(lines), base)
    reject(lines[:-4] + lines[-3:])
    reject(lines[:-4] + [lines[-3], lines[-4], *lines[-2:]])
    reject(lines[:-4] + [*lines[-3:], lines[-4]])
    for old, new in (
        ("valid=1ffff", "valid=00fff"),
        ("reason=ok", "reason=ana-gate"),
        ("LOCK_UNKNOWN", "LOCKED"),
        ("generation=1", "generation=2"),
        ("210000000", "209999999"),
        ("/00000004/", "/00000000/"),
        ("02000000", "ffffffff"),
    ):
        reject(lines[:-2] + [lines[-2].replace(old, new), lines[-1]])
    reject([line.replace("disabled_verified=1", "disabled_verified=0") for line in lines])
    reject([line for line in lines if "S31_MAC_TX_ISOLATION" not in line])
print("D68_HOST_PARSER_SYNTHETIC_PASS")
