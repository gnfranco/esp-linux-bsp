#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the single D81-pinned ECO0 ROM call target."""
import argparse
from pathlib import Path
import re
import struct

CALLER, RAW, TARGET, WORDS = 0x2f823f10, 0x1c9030ef, 0x2f8278d8, 128

def require(ok, why):
    if not ok:
        raise ValueError(why)

def target_of(caller, raw):
    require(caller == CALLER and raw == RAW and raw & 0xfff == 0x0ef,
            "unexpected pinned call/JAL ra")
    off = ((raw >> 31) << 20) | (((raw >> 12) & 255) << 12) | (((raw >> 20) & 1) << 11) | (((raw >> 21) & 1023) << 1)
    if off & (1 << 20):
        off -= 1 << 21
    target = caller + off
    require(target == TARGET and 0x2f800000 <= target <= 0x2f850000 - 4*WORDS and target % 4 == 0, "target")
    return target

def validate(log):
    rows = [line.strip() for line in log.splitlines() if "D82_ROM_" in line]
    require(len(rows) == WORDS+4, "record count")
    require(rows[0] == "D82_ROM_CHIP 00000020 ECO 00000000", "chip/ECO")
    require(rows[-1] == "D82_ROM_READ_COMPLETE", "completion")
    m = re.fullmatch(r"D82_ROM_CALL ([0-9a-f]{8}) ([0-9a-f]{8})", rows[1])
    require(bool(m), "call format")
    target = target_of(*(int(x, 16) for x in m.groups()))
    require(rows[2] == f"D82_ROM_TARGET {target:08x}", "target record")
    data = bytearray()
    for i, row in enumerate(rows[3:-1]):
        m = re.fullmatch(r"D82_ROM_WORD ([0-9a-f]{8}) ([0-9a-f]{8})", row)
        require(bool(m), "word format")
        address, value = (int(x, 16) for x in m.groups())
        require(address == target+4*i, "word address/order")
        data.extend(struct.pack("<I", value))
    return bytes(data)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("log", type=Path)
    p.add_argument("--private-output", type=Path)
    args = p.parse_args()
    try:
        body = validate(args.log.read_text())
        if args.private_output:
            args.private_output.write_bytes(body)
        print(f"D82_ROM_SOURCE_VALIDATED caller={CALLER:08x} target={TARGET:08x} paired_words={WORDS}")
    except (OSError, ValueError, IndexError) as err:
        p.exit(1, str(err)+"\n")
