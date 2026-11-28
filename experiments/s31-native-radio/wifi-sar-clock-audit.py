#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline verification of S31 SAR clock/reset prerequisites."""
import hashlib
import pathlib
import re

root = pathlib.Path.home() / "deps/s31-research/wifi-first-20261127"
pins = root / "phy-adc-clocks-10"
manifest = (pins / "sources.tsv").read_bytes()
assert hashlib.sha256(manifest).hexdigest() == "52017f3a434595bc7e4a13a94dda303f99defc4a032fbb53c4eec6d1853bcc77"
files = {}
for row in manifest.decode().splitlines():
    blob, sha, rel = row.split("\t")
    data = (pins / rel).read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha, rel
    assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == blob, rel
    files[rel] = data.decode()
def source(suffix):
    match = [s for p, s in files.items() if p.endswith(suffix)]
    assert len(match) == 1, suffix
    return match[0]
def define(src, name, value):
    assert re.search(r"(?m)^#define\s+" + name + r"\s+" + re.escape(value) + r"(?:\s|$)", src), name
h = source("/lp_peri_clkrst_reg.h")
a = source("/lp_clkrst_reg.h")
define(h, "LP_PERICLKRST_ADC_CTRL_REG", "(DR_REG_LP_PERICLKRST_BASE + 0x20)")
define(h, "LP_PERICLKRST_LP_ADC_CLK_EN_S", "30")
define(h, "LP_PERICLKRST_LP_ADC_RST_EN_S", "31")
define(a, "LP_AONCLKRST_ANAPERI_REG", "(DR_REG_LP_AONCLKRST_BASE + 0x18)")
define(a, "LP_AONCLKRST_LP_ANAPERI_RST_EN_S", "31")
for src, name, base, expected in (
    (h, "LP_PERICLKRST_DATE", "DR_REG_LP_PERICLKRST_BASE", 0x02509110),
    (a, "LP_AONCLKRST_DATE", "DR_REG_LP_AONCLKRST_BASE", 0x02507300),
):
    define(src, name + "_REG", "(" + base + " + 0x3fc)")
    assert re.search(r"/\*\* " + name + r" : R/W; bitpos: \[30:0\]; default: " + str(expected) + r";", src)
print("S31_ADC_CLOCK_PINNED_AUDIT_PASS", len(files), "files")
print("Read-only prerequisites; no clock or power changes authorized.")
