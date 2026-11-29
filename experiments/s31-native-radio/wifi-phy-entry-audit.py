#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Audit the pinned S31 PHY archive offline. Never execute target code."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

RESEARCH = Path("deps/s31-research/wifi-first-20261127")
ARCHIVE = Path("deps/s31-radio-v6.1.1/esp-phy-lib/esp32s31/libphy.a")
HEADER = RESEARCH / "phy-resource-sources-02/components/esp_phy/include/esp_phy_init.h"
CALLER = RESEARCH / "nonrom-sources/components/esp_phy/src/phy_init.c"
PHY_MAP = RESEARCH / "phy-regi2c-sources-11/components/esp_rom/esp32s31/ld/esp32s31.rom.phy.ld"
PINS = {
    ARCHIVE: "116c7c3a55e2ddfd7937edad2667b5d64717f1967519a0201ca6354246f0b1a2",
    HEADER: "c872f340de7a88f306d8bca90697b03f86834c956ab13b1b3893294e12cf95f9",
    CALLER: "8743914fc5303075f04a926f4fe64465c9fdb4d903800594d620e1536bde901d",
    PHY_MAP: "748c4e0f5025669eee634d65db18d9d82837d1c7fa48c35381aead1cc9a99edf",
}
ROOTS = ("register_chipv7_phy", "phy_close_rf", "phy_xpd_tsens", "phy_wait_freq_hw_hop_done")
PREFIX = "toolchains/s31-linux-gcc-15.2.0-5/bin/riscv32-esp-linux-musl-"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(home, out):
    def run(tool, *args):
        return subprocess.check_output([str(home / (PREFIX + tool)), *args],
                                       cwd=out, text=True, env={**os.environ, "LC_ALL": "C"})

    for path, pin in PINS.items():
        require(digest((home / path).read_bytes()) == pin, f"SHA-256 mismatch: {path}")

    roots = [option for name in ROOTS for option in ("-u", name)]
    run("ld", "-m", "elf32lriscv", "-r", "--gc-sections", "--no-relax", *roots,
        "-Map=archive.map", "-o", "phy-entry.o", home / ARCHIVE)
    symbols = run("nm", "-g", "phy-entry.o")
    for name in ROOTS:
        require(re.search(rf"^[0-9a-f]+ T {name}$", symbols, re.M), f"missing root {name}")
    elf = run("readelf", "-h", "phy-entry.o")
    require("ELF32" in elf and "RISC-V" in elf and "single-float ABI" in elf,
            "unexpected target ABI")
    undefined = run("nm", "-u", "phy-entry.o")
    names = [line.split()[-1] for line in undefined.splitlines() if line.strip()]
    require(len(names) == 144 and len(set(names)) == len(names), "unexpected symbol closure")
    (out / "undefined.txt").write_text(undefined)
    sized = run("nm", "-S", "phy-entry.o")
    for name in ("phy_i2c_enter_critical", "phy_i2c_exit_critical"):
        require(re.search(rf"^[0-9a-f]+ 0*2 W {name}$", sized, re.M),
                f"unexpected weak callback: {name}")
        code = run("objdump", "-d", f"--disassemble={name}", "phy-entry.o")
        require(re.search(rf"<{name}>:\s*\n\s*[0-9a-f]+:\s+8082\s+ret\b", code),
                f"unexpected callback body: {name}")
    manifest = home / RESEARCH / "rom-sources.tsv"
    require(digest(manifest.read_bytes()) == "ee1ac73f713526b2a5ac051d1f074b8a3f6a4ef39dd6a1755d1a5d8956a5659d",
            "ROM manifest mismatch")
    addresses = {}
    for line in manifest.read_text().splitlines():
        blob, name = line.split("\t")
        data = (manifest.parent / "rom-maps" / name).read_bytes()
        require(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == blob,
                f"ROM map mismatch: {name}")
        for sym, addr in re.findall(r"\b([A-Za-z_][A-Za-z_0-9]*)\s*=\s*(0x[0-9a-fA-F]+)\s*;", data.decode()):
            addresses.setdefault(sym, set()).add(int(addr, 16))
    require(all(len(addresses.get(n, ())) <= 1 for n in names), "ambiguous ROM mapping")
    unmapped = sorted(n for n in names if n not in addresses)
    (out / "rom-matches.tsv").write_text("".join(f"{n}\t" + (hex(next(iter(addresses[n]))) if n in addresses else "UNMAPPED") + "\n" for n in names))
    print("S31_PHY_ENTRY_OFFLINE_PASS", "undefined", len(names), "direct ROM matches", len(names)-len(unmapped))
    print("UNMAPPED", *unmapped)
    print("ELF SHA256", digest((out / "phy-entry.o").read_bytes()))
    print("Weak critical callbacks: ret only; real synchronization required.")
    print("EXECUTION_ALLOWED=false")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--private-output-parent", type=Path,
                        help="retain results in a new mode-0700 private research directory")
    args = parser.parse_args()
    os.umask(0o077)
    if args.private_output_parent:
        out = Path(tempfile.mkdtemp(prefix="s31-phy-entry-", dir=args.private_output_parent))
        print(f"Private output {out}")
        audit(args.home.resolve(), out)
    else:
        with tempfile.TemporaryDirectory(prefix="s31-phy-entry-") as tmp:
            audit(args.home.resolve(), Path(tmp))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"FAIL {error}")
