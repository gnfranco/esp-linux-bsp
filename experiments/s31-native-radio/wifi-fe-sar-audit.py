#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline source identity and SAR/FE contract audit; no hardware access."""
import hashlib
import pathlib
import re

root = pathlib.Path.home() / "deps/s31-research/wifi-first-20261127"
pins = {
    "phy-fe-sources-07": "67ff12466c81367983075d799ef8b64f92e54e54bed712ba75939a14766aa7ab",
    "phy-sar-sources-08": "394709f86a835d51a5a19c047f62a11de2269bb4669b239b7b10c6c823a496f7",
    "phy-adc-register-sources-09": "e852f84397a8550d6ad0bba74c160d4aa31b279d5d08ad68969832b2a8d0b12c",
}
files = {}
for directory, expected in pins.items():
    path = root / directory
    manifest = (path / "sources.tsv").read_bytes()
    assert hashlib.sha256(manifest).hexdigest() == expected
    for row in manifest.decode().splitlines():
        blob, sha, rel = row.split("\t")
        data = (path / rel).read_bytes()
        assert hashlib.sha256(data).hexdigest() == sha, rel
        assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == blob, rel
        files[rel] = data.decode()
def source(suffix):
    match = [s for p, s in files.items() if p.endswith(suffix)]
    assert len(match) == 1, suffix
    return match[0]
sar = source("/sar_periph_ctrl.c")
for name in ("pwdet", "adc_oneshot", "adc_continuous"):
    for op in ("acquire", "release"):
        assert re.search(r"void sar_periph_ctrl_" + name + "_power_" + op +
                         r"\(void\)\s*\{\s*s_sar_power_" + op + r"\(\);", sar)
for token in ("regi2c_saradc_enable();", "regi2c_saradc_disable();",
              "s_sar_power_on_cnt++", "s_sar_power_on_cnt--", "rtc_spinlock"):
    assert token in sar
ll = source("/sar_ctrl_ll.h")
for token in ("force_val = 0;", "force_val = 3;", "force_val = 2;",
              "ADC.ctrl0.xpd_sar1_force = force_val;",
              "ADC.ctrl1.xpd_sar2_force = force_val;"):
    assert token in ll
reg = source("/adc_reg.h")
def define(name, value):
    assert re.search(r"(?m)^#define\s+" + name + r"\s+" + re.escape(value) + r"(?:\s|$)", reg), name
for i in (1, 2):
    define("ADC_CTRL" + str(i-1) + "_REG", "(DR_REG_ADC_BASE + 0x" + str((i-1)*4) + ")")
    define("ADC_XPD_SAR" + str(i) + "_FORCE_S", "26")
    define("ADC_SAR" + str(i) + "_CONTINUE_MODE_EN_S", "25")
define("ADC_CTRL_DATE_REG", "(DR_REG_ADC_BASE + 0x3fc)")
print("S31_FE_SAR_PINNED_AUDIT_PASS", len(files), "files")
print("SAR force policy is not proof of idle hardware; no MMIO or RF authorized")
