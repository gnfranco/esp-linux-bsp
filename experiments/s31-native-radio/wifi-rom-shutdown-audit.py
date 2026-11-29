#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify private ECO0 ROM samples, without running any captured code."""
import hashlib
import pathlib
import struct
import sys
from collections import defaultdict

PINS = {
    "dis_freq": ("phy_dis_hw_set_freq", 0x2f8012ac, 0x2f824fb2, 20,
                 "da177c523d5ff766e0ece321a67cb2c83e90e6d9b64bfb59bd61384d85a7b3e3"),
    "wait_freq": ("phy_wait_freq_set_busy", 0x2f8012b0, 0x2f824fc6, 14,
                  "6584ec8f1ca72eb10f7c2d22cde5f6b35bd04aefd11c6333461d4fa3226e58be"),
    "force_txrx_off": ("phy_force_txrx_off", 0x2f8013ec, 0x2f827bb0, 102,
                      "caeb74e9ee1c47dd4773f278d3b9082bdd5b8eadbcae176a84a84b843db47dfe"),
    "i2c_master_reset": ("phy_i2c_master_reset", 0x2f80122c, 0x2f8260d0, 116,
                         "4c2005a035a7d86df9e8027b79b71651dfed15afd23327eced9441945fb5ed1a"),
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def verify(snapshot, rommap):
    rows = defaultdict(list)
    entries = {}
    for line in snapshot.splitlines():
        p = line.split()
        name = p[1]
        require(name in PINS, "unknown name")
        if p[0] == "ROM_ENTRY":
            addr, word, target = (int(x, 16) for x in p[2:])
            require(name not in entries and word & 0xfff == 0x6f, "entry encoding")
            imm = ((word >> 31) << 20) | (((word >> 12) & 255) << 12) | \
                  (((word >> 20) & 1) << 11) | (((word >> 21) & 1023) << 1)
            if imm & (1 << 20):
                imm -= 1 << 21
            require(target == addr + imm, "JAL target")
            entries[name] = addr, target
        elif p[0] == "ROM_WORD":
            rows[name].append(tuple(int(x, 16) for x in p[2:]))
        else:
            raise ValueError("unknown row")
    require(set(entries) == set(rows) == set(PINS), "incomplete sample")
    for name, (sym, addr, target, n, digest) in PINS.items():
        require(f"{sym} = 0x{addr:x};" in rommap, "linker map")
        require(entries[name] == (addr, target), "entry pin")
        base = target & ~3
        seq = rows[name]
        require([a for a, _ in seq] == list(range(base, base + 256, 4)), "word order")
        raw = b"".join(struct.pack("<I", w) for _, w in seq)[target-base:target-base+n]
        require(hashlib.sha256(raw).hexdigest() == digest, "body fingerprint " + name)
    # Semantics were independently checked with GNU RV32 objdump on these
    # exact body fingerprints; no function call or generic aperture grant.
    print("S31_ROM_SHUTDOWN_FINGERPRINT_PASS 4/4")
    print("ROM frequency wait: poll 0x20100028 bit8 until set (no software timeout)")
    print("Frequency disable: set bit31 at 0x2010001c, tail-call common helper with a0=2")
    print("TX/RX force: field bits11:8 at 0x20100890, branch by argument")
    print("I2C reset: callbacks, test bit25, write reset bit26, poll bit25")
    print("RF_QUIESCENCE_NOT_ESTABLISHED; VENDOR_EXECUTION_ALLOWED=false")


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: wifi-rom-shutdown-audit.py PRIVATE_SNAPSHOT ROM_PHY_LD")
    snapshot = pathlib.Path(sys.argv[1]).read_text()
    rommap = pathlib.Path(sys.argv[2]).read_text()
    verify(snapshot, rommap)
    # Reject mutated map, entry and body words.
    lines = snapshot.splitlines()
    idx = next(i for i, x in enumerate(lines) if x.startswith("ROM_WORD wait_freq "))
    parts = lines[idx].split()
    parts[-1] = f"{int(parts[-1], 16) ^ (1 << 16):08x}"
    changed = lines[:]
    changed[idx] = " ".join(parts)
    for s, m in ((snapshot, rommap.replace("phy_wait_freq_set_busy = 0x2f8012b0;",
                                           "phy_wait_freq_set_busy = 0x2f8012b4;")),
                 (snapshot.replace("5072306f", "507230ef"), rommap),
                 ("\n".join(changed), rommap)):
        try:
            verify(s, m)
        except ValueError:
            continue
        raise ValueError("negative accepted")
    print("S31_ROM_SHUTDOWN_NEGATIVE_TESTS_PASS 3/3")


if __name__ == "__main__":
    main()
