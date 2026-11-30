#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract static relocation order from a local S31 PHY archive.
Not a dynamic trace: branches may skip sites; ROM targets are not decoded.
No vendor object or disassembly is written into the source repository.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

FUNCTIONS = (
    "register_chipv7_phy", "phy_rf_init", "phy_bias_reg_set",
    "phy_open_i2c_xpd_new",
)
CALL = re.compile(r"^\s*([0-9a-f]+):\s+R_RISCV_CALL(?:_PLT)?\s+(\S+)")
HEADER = re.compile(r"^\s*[0-9a-f]+ <([^>]+)>:$")

def extract(objdump, archive, name):
    output = subprocess.check_output(
        [objdump, "-dr", "--disassemble=" + name, str(archive)], text=True
    )
    active = False
    found = False
    sites = []
    for line in output.splitlines():
        if line.startswith("Disassembly of section") or "file format " in line:
            active = False
        header = HEADER.match(line)
        if header and header.group(1) == name:
            if found:
                raise ValueError(f"duplicate symbol {name}")
            active = found = True
        if active and (call := CALL.match(line)):
            sites.append({"offset": "0x" + call.group(1), "target": call.group(2)})
    if not found or not sites:
        raise ValueError(f"missing function or call sites: {name}")
    return sites

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--objdump", required=True)
    parser.add_argument("--archive", required=True, type=Path)
    args = parser.parse_args()
    manifest = {
        "archive_sha256": hashlib.sha256(args.archive.read_bytes()).hexdigest(),
        "kind": "static relocation sites, not executed sequence",
        "functions": {name: extract(args.objdump, args.archive, name)
                      for name in FUNCTIONS},
    }
    print(json.dumps(manifest, indent=2))

if __name__ == "__main__":
    main()
