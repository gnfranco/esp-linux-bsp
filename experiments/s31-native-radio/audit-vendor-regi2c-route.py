#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Decode the qualified vendor reference ELF locally; no hardware access.

Requires pyelftools from the existing ESP-IDF environment.
The pinned addresses are valid only for the exact qualified ELF hash.
No vendor object files or disassembly are published.
"""
import argparse
import hashlib
import struct
from pathlib import Path

ELF_SHA256 = "86e6d9085d08c23cac1a058efd078a35d7ff5c9fdc384790be58957ffdcca6ef"
HOST_TABLE = 0x2F013D20
MASK_TABLE = 0x2F013D4C
HOST_TARGET = {0x2F003222: 0, 0x2F003244: 1}
SLAVES = (
    (0x67, "BB"), (0x6B, "TXRF"), (0x63, "SDM"), (0x62, "RFPLL"),
    (0x6A, "BIAS"), (0x66, "BBPLL"), (0x61, "ULP"),
    (0x10, "SAR_MASTER"), (0x11, "SAR_SLAVE"), (0x69, "PERIF"),
    (0x0C, "APLL"), (0x0A, "CPLL"), (0x0B, "MPLL"), (0x6D, "DIG_REG"),
)


def decode(hosts, masks):
    if len(hosts) != 11 or len(masks) != 100:
        raise ValueError("unexpected dispatch table size")
    rows = []
    route = 0
    for bit, (slave, name) in enumerate(SLAVES):
        target = hosts[slave - 0x61] if 0x61 <= slave <= 0x6B else 0x2F003222
        host = HOST_TARGET[target]
        mask = masks[slave - 10]
        if mask != 1 << (bit + 2):
            raise ValueError(f"{name}: vendor selector disagrees with SDK HAL")
        if host == 0:
            route |= 1 << (bit + 4)
        rows.append((name, slave, host, mask, (~mask) & 0xFFFFFF))
    if route != 0x3FA00:
        raise ValueError(f"unexpected routing mask {route:#x}")
    return route, rows


def extract(path):
    from elftools.elf.elffile import ELFFile

    if hashlib.sha256(path.read_bytes()).hexdigest() != ELF_SHA256:
        raise ValueError("unqualified reference ELF")
    with path.open("rb") as f:
        elf = ELFFile(f)

        def load(addr, size):
            for section in elf.iter_sections():
                base = section["sh_addr"]
                if (section["sh_type"] != "SHT_NOBITS"
                        and base <= addr
                        and addr + size <= base + section["sh_size"]):
                    return section.data()[addr - base:addr - base + size]
            raise ValueError(f"missing ELF table {addr:#x}")

        return decode(struct.unpack("<11I", load(HOST_TABLE, 44)),
                      struct.unpack("<100H", load(MASK_TABLE, 200)))


def self_test():
    hosts = [0x2F003244 if s in (0x61, 0x62, 0x63, 0x67, 0x6A, 0x6B)
             else 0x2F003222 for s in range(0x61, 0x6C)]
    masks = [0] * 100
    for bit, (slave, _) in enumerate(SLAVES):
        masks[slave - 10] = 1 << (bit + 2)
    route, rows = decode(hosts, masks)
    assert route == 0x3FA00 and len(rows) == 14
    assert rows[4] == ("BIAS", 0x6A, 1, 0x40, 0xFFFFBF)
    assert rows[5] == ("BBPLL", 0x66, 0, 0x80, 0xFFFF7F)
    for index in range(len(SLAVES)):
        bad = masks.copy()
        bad[SLAVES[index][0] - 10] ^= 1
        try:
            decode(hosts, bad)
        except ValueError:
            pass
        else:
            raise AssertionError("accepted wrong selector")
    for slave in (0x61, 0x62, 0x63, 0x67, 0x66, 0x6A, 0x6B, 0x69):
        bad = hosts.copy()
        i = slave - 0x61
        bad[i] = 0x2F003244 if bad[i] == 0x2F003222 else 0x2F003222
        try:
            decode(bad, masks)
        except ValueError:
            pass
        else:
            raise AssertionError("accepted wrong master")
    print("VENDOR_ROUTE_MODEL_PASS 14 selectors, 8 master mutations rejected")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elf", type=Path, nargs="?")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    if args.elf is not None:
        route, rows = extract(args.elf)
        for name, slave, host, mask, selector in rows:
            print(f"{name:11} slave={slave:02x} host={host} mask={mask:04x}"
                  f" selector={selector:06x}")
        print(f"VENDOR_ROUTE_TABLE_PASS mask={route:06x} baseline4={route | 4:06x}")
    elif not args.self_test:
        parser.error("provide a reference ELF or --self-test")
