#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify pinned S31 modem register facts; no hardware access."""
import hashlib
import pathlib
import re
import sys

home = pathlib.Path.home()
root = home / "deps/s31-research/wifi-first-20261127"
pins = root / "phy-register-sources-03"
manifest = (pins / "sources.tsv").read_bytes()
assert hashlib.sha256(manifest).hexdigest() == "6b97ec7f28facc949e317f959641d4de8c31c5648e27b258e262ee1f6069ff61"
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
    assert re.search(r"(?m)^#define\s+" + re.escape(name) + r"\s+" + re.escape(value) + r"(?:\s|$)", src), name
def field(src, name, n):
    define(src, name + "_S", str(n))
hp = source("/hp_sys_clkrst_reg.h")
mb = source("/modem/reg_base.h")
sb = source("/register/soc/reg_base.h")
syscon = source("/modem_syscon_reg.h")
lpcon = source("/modem_lpcon_reg.h")
hal = source("/modem_clock_hal.c")
define(sb, "DR_REG_HP_SYS_CLKRST_BASE", "0x20587000")
define(mb, "MODEM_BASE", "0x20100000")
define(mb, "MODEM_PWR_BASE", "0x2010D000")
define(mb, "DR_REG_MODEM_SYSCON_BASE", "(MODEM_BASE + 0x9C00)")
define(mb, "DR_REG_MODEM_LPCON_BASE", "(MODEM_PWR_BASE + 0x2000)")
define(hp, "HP_SYS_CLKRST_MODEM_CTRL0_REG", "(DR_REG_HP_SYS_CLKRST_BASE + 0x40)")
define(hp, "HP_SYS_CLKRST_MODEM_CONF_REG", "(DR_REG_HP_SYS_CLKRST_BASE + 0x1e0)")
field(hp, "HP_SYS_CLKRST_REG_MODEM_CLK_EN", 0)
for name, bit in (("APB_CLK_EN", 0), ("RST_EN", 1), ("CLK_EN", 2),
                  ("CLK_SOURCE_SEL", 3), ("PLL_CLK_EN", 4), ("XTAL_CLK_EN", 5)):
    field(hp, "HP_SYS_CLKRST_MODEM_" + name, bit)
define(syscon, "MODEM_SYSCON_CLK_CONF_REG", "(DR_REG_MODEM_SYSCON_BASE + 0x4)")
define(syscon, "MODEM_SYSCON_CLK_CONF1_REG", "(DR_REG_MODEM_SYSCON_BASE + 0x14)")
define(syscon, "MODEM_SYSCON_MODEM_RST_CONF_REG", "(DR_REG_MODEM_SYSCON_BASE + 0x10)")
define(lpcon, "MODEM_LPCON_CLK_CONF_REG", "(DR_REG_MODEM_LPCON_BASE + 0x18)")
for name, bit in (("WIFIBB_44M", 2), ("WIFIBB_80X1", 7), ("WIFIMAC", 9),
                  ("WIFI_APB", 10), ("FE_80M", 13), ("FE_160M", 14),
                  ("FE_APB", 15), ("BT_APB", 16), ("BTBB", 17),
                  ("FE_PWDET_ADC", 19), ("FE_ADC", 20), ("FE_DAC", 21)):
    field(syscon, "MODEM_SYSCON_CLK_" + name + "_EN", bit)
# SEC_APB is in a different register; never combine it with CLK_CONF1.
field(syscon, "MODEM_SYSCON_CLK_MODEM_SEC_APB_EN", 28)
field(syscon, "MODEM_SYSCON_RST_WIFIBB", 8)
field(syscon, "MODEM_SYSCON_RST_WIFIMAC", 9)
for name, bit in (("WIFIPWR", 0), ("COEX", 1), ("I2C_MST", 2)):
    field(lpcon, "MODEM_LPCON_CLK_" + name + "_EN", bit)
assert "HP_SYS_CLKRST.modem_conf.val = enable ? 0x3d : 0x25;" in hal
ana = root / "phy-analog-sources-04"
manifest = (ana / "sources.tsv").read_bytes()
assert hashlib.sha256(manifest).hexdigest() == "3cb7ca5c721c12f7791dfa237e2481851342c49ee35c6bed3681249df4d262d2"
for row in manifest.decode().splitlines():
    blob, sha, rel = row.split("\t")
    data = (ana / rel).read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha, rel
    assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == blob, rel
    files[rel] = data.decode()
ll = source("/esp32s31/include/hal/regi2c_ctrl_ll.h")
assert "#define ANA_I2C_MST_CLK_HAS_ROOT_GATING 1" in ll
assert "MODEM_LPCON.clk_conf.clk_i2c_mst_en = en;" in ll
phy = (root / "phy-init-sources/components/esp_phy/esp32s31/include/phy_init_deps.h").read_bytes()
assert hashlib.sha256(phy).hexdigest() == "77191114c56a6657c7779d195ddc5657e7496531cc34faf4454345e2ad03caea"
define(phy.decode(), "PHY_INIT_MODEM_CLOCK_REQUIRED_BITS", "0x38E5FF")
assert (0x17b | (1 << 2) | (1 << 7) | (1 << 10) | 0x38e000) == 0x38e5ff
print("S31_MODEM_CLOCK_PINNED_REGISTER_AUDIT_PASS", len(files) + 1, "files")
print("EXECUTION_ALLOWED=false; no register access authorized")
