#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise all-phase matching and static, intra-phase and inter-phase liveness."""
import struct

from test_validate_d68 import base, fixture
from validate_d70b2 import ACCESS, CALICFG_INDEX, CALICFG_RDY, CONFIG, PHASES, TAG, validate


def vector(words, repeats):
    packed = struct.pack(f"<{len(words)}I", *words).hex()
    return "/".join([packed] * repeats)


def trace(phase_counts):
    lines = fixture(False)
    observed = lines[:-4]
    for phase, ns, snapshot, counts in zip(
            PHASES, (1_000_000, 10_000_000, 210_000_000), lines[-4:-1], phase_counts):
        identity = f"v=1 generation=1 attempt=1 phase={phase} ns={ns}"
        raw = "/".join(f"{n << 7 | 1:08x}" for n in counts)
        live = "changed" if len(set(counts)) > 1 else "unknown"
        observed.extend([
            snapshot,
            f"S31_RX_LP_ROUTE {identity} addr=2010f00c valid=1 reason=ok raw=00000000",
            f"S31_RX_LP_ROOT {identity} valid=1 reason=ok live=unknown "
            "root=04000000 probe=00000000 power=40000000",
            f"{TAG}{identity} begin={ns + 100} end={ns + 200} valid=1 reason=ok "
            f"live={live} samples=5 raw={raw} timeout=" + "/".join(["ffffff98"] * 5)
            + f" access_le={vector(ACCESS, 4)} config_le={vector(CONFIG, 2)}",
        ])
    return observed + lines[-1:]


def reject(lines):
    try:
        validate("\n".join(lines), base)
    except RuntimeError:
        return
    raise AssertionError("invalid D70-B2 evidence accepted")


static = (261,) * 5
for counts, expected in (
        ((static, static, static), "UNKNOWN"),
        ((static, (260,) * 5, static), "LIVE_OBSERVED"),
        ((static, static, (261, 261, 260, 261, 261)), "LIVE_OBSERVED")):
    lines = trace(counts)
    assert validate("\n".join(lines), base) == (expected, dict(zip(PHASES, counts)))

lines = trace((static, static, static))
rdy_config = list(CONFIG)
rdy_config[CALICFG_INDEX] |= CALICFG_RDY
base_config = vector(CONFIG, 1)
rdy = vector(rdy_config, 1)
for pair in ((rdy, base_config), (base_config, rdy), (rdy, rdy)):
    changed = [line.replace(f"config_le={base_config}/{base_config}",
                            f"config_le={pair[0]}/{pair[1]}") for line in lines]
    assert validate("\n".join(changed), base) == ("UNKNOWN", dict.fromkeys(PHASES, static))
for bit in range(32):
    if bit == 15:
        continue
    wrong = list(rdy_config)
    wrong[CALICFG_INDEX] ^= 1 << bit
    reject([line.replace(f"config_le={base_config}/{base_config}",
                         f"config_le={base_config}/{vector(wrong, 1)}") for line in lines])
for i, line in enumerate(lines):
    if not line.startswith(TAG):
        continue
    reject(lines[:i] + lines[i + 1:])
    reject(lines[:i] + [line] + lines[i:])
    reject(lines[:i - 1] + [line, lines[i - 1]] + lines[i + 1:])
    for old, new in (("generation=1", "generation=2"), ("ns=", "ns=9"),
                     ("begin=", "begin=9"), ("end=", "end=0"),
                     ("valid=1", "valid=0"), ("reason=ok", "reason=guard"),
                     ("live=unknown", "live=changed"), ("samples=5", "samples=4"),
                     ("00008281", "00008280"), ("00008281", "00008283"),
                     ("00008281", "00000001"), ("00008281", "0000fa81"),
                     ("ffffff98", "ffffff99"), ("access_le=03", "access_le=01"),
                     ("config_le=42", "config_le=43")):
        reject(lines[:i] + [line.replace(old, new, 1)] + lines[i + 1:])
reject([line.replace("root=04000000", "root=04800000") for line in lines])
print("D70B2_TIMG0_VALIDATOR_SYNTHETIC_PASS")
