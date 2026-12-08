#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate a bounded ECO0 code-source capture, without executing ROM."""
import argparse
from pathlib import Path
import re
import struct

LO, HI = 0x2f800000, 0x2f850000
ENTRIES = (0x2f801628, 0x2f80157c)
WORDS = 128
HEX = r"([0-9a-f]{8})"

def require(ok, why):
    if not ok:
        raise ValueError(why)

def target_of(entry, raw):
    require(raw & 0xfff == 0x06f, "not JAL x0")
    imm = ((raw >> 31) << 20) | (((raw >> 12) & 255) << 12) | (((raw >> 20) & 1) << 11) | (((raw >> 21) & 1023) << 1)
    if imm & (1 << 20):
        imm -= 1 << 21
    target = entry + imm
    start = target & ~3
    require(LO <= start <= HI - 4 * WORDS, "target outside bounded ROM")
    return target

def validate(log):
    rows = [line.strip() for line in log.splitlines() if "D81_ROM_" in line]
    require(len(rows) == 2 + len(ENTRIES) * (2 + WORDS), "record count")
    require(rows[0] == "D81_ROM_CHIP 00000020 ECO 00000000", "chip/ECO")
    require(rows[-1] == "D81_ROM_READ_COMPLETE", "completion")
    results = []
    seen = {}
    i = 1
    for entry in ENTRIES:
        def parse(tag, n):
            nonlocal i
            m = re.fullmatch("D81_ROM_" + tag + " " + " ".join([HEX] * n), rows[i])
            i += 1
            require(bool(m), "malformed " + tag)
            return tuple(int(x, 16) for x in m.groups())
        en, raw = parse("ENTRY", 2)
        require(en == entry, "entry order")
        target = target_of(en, raw)
        require(parse("TARGET", 2) == (en, target), "target mismatch")
        start = target & ~3
        data = bytearray()
        for j in range(WORDS):
            owner, address, value = parse("WORD", 3)
            require((owner, address) == (entry, start + 4 * j), "word owner/order")
            require(seen.setdefault(address, value) == value, "overlap mismatch")
            data.extend(struct.pack("<I", value))
        results.append((entry, target, bytes(data[target - start:])))
    require(i == len(rows) - 1, "trailing records")
    return results

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("log", type=Path)
    p.add_argument("--private-output", type=Path)
    args = p.parse_args()
    try:
        results = validate(args.log.read_text())
        for entry, target, data in results:
            print(f"entry={entry:08x} target={target:08x} prefix_bytes={len(data)}")
            if args.private_output:
                (args.private_output / f"{entry:08x}-{target:08x}.bin").write_bytes(data)
        print("D81_ROM_SOURCE_VALIDATED entries=2 paired_words=256")
    except (OSError, ValueError, IndexError) as err:
        p.exit(1, str(err) + "\n")
