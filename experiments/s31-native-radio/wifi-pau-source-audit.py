#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Audit the S31 PAU/REGDMA controller contract; no hardware access."""
import hashlib
import pathlib
import re
import subprocess
import sys

REV = "08e0d30a74ad0bfd5a34933142b80f45619ee410"
SOC = "components/soc/esp32s31/register/soc/"
HAL = "components/esp_hal_pmu/esp32s31/"
PINS = {
    SOC + "hp_sys_clkrst_reg.h": ("1235ea780e78678e678c812d2a252a6d9090448e", "1ea5f6783bf861b4f59e90799db46e5746ce0f6d52440ec0339661a5f9241043"),
    SOC + "pau_reg.h": ("01e5edc706fc5be240d838f4bc6cbf6d777a0ecd", "722279920e9d5b9738e0aafd50667db21ea88059e6348ae1ecd4db86ef6b4722"),
    SOC + "lp_system_reg.h": ("e2993d60854e5d592d0b05fd7be3e241c94320f9", "039f3391c37cec8580615795080e26dfa26219ab1d9f00faecbb574f9f474992"),
    SOC + "reg_base.h": ("5fef3e546e096dfeddf099debd60c88f498966a4", "24a0c98ca63b042ed32d42c5566b979d412e04ec7b1b9d305bb7addc12577f9d"),
    HAL + "pau_hal.c": ("682d85b3541ef14e4b1a4738b251670dc9dc9ff7", "cbccab886f97ac0de4937574be3127c2a32ba076544a81b31dad19dc89e4c1c1"),
    HAL + "include/hal/pau_ll.h": ("87f4ed0a6174cd870d6715c740301c3926ae6ea9", "df2c61d9485fded5b8f23a9098f0b7e2a15dbed9000944d7ca96c8b4a4041807"),
    "components/hal/esp32s31/include/hal/lp_sys_ll.h": ("8b87fac2d75eed3e83e0de65e2c6fc666ee2f4c2", "87dd7e4bc6357bb2d75a9859cba35d738ced3b8b8555d7fec828033ec9036bbc"),
    "components/esp_hw_support/lowpower/port/esp32s31/sleep_phy.c": ("6f3d214bd162077b10cb13e291bdc0d227957563", "a5a12ee7d110c8d199b72f0e1c97e3f2c569259497915b12df132aed71cf20f5"),
}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def main(repo):
    files = {}
    for path, (blob, digest) in PINS.items():
        data = subprocess.check_output(["git", "-C", str(repo), "show", REV + ":" + path])
        header = b"blob " + str(len(data)).encode() + b"\0"
        require(hashlib.sha1(header + data).hexdigest() == blob, path + " blob")
        require(hashlib.sha256(data).hexdigest() == digest, path + " SHA256")
        files[path] = data.decode()
    def define(path, name, value):
        pat = r"(?m)^#define\s+" + name + r"\s+" + re.escape(value) + r"(?:\s|$)"
        require(re.search(pat, files[path]), name)
    def contains(path, value):
        require(value in files[path], path + ": " + value)
    base = SOC + "reg_base.h"
    for name, value in (("DR_REG_PAU_BASE", "0x20341000"),
                        ("DR_REG_LP_SYS_BASE", "0x20700000"),
                        ("DR_REG_HP_SYS_CLKRST_BASE", "0x20587000")):
        define(base, name, value)
    hp = SOC + "hp_sys_clkrst_reg.h"
    define(hp, "HP_SYS_CLKRST_REGDMA_CTRL0_REG", "(DR_REG_HP_SYS_CLKRST_BASE + 0x80)")
    define(hp, "HP_SYS_CLKRST_REG_REGDMA_SYS_CLK_EN_S", "0")
    define(hp, "HP_SYS_CLKRST_REG_REGDMA_RST_EN_S", "1")
    lp = SOC + "lp_system_reg.h"
    for index, off in enumerate(("0x154", "0x158", "0x15c")):
        define(lp, "LP_SYSTEM_REG_BACKUP_DMA_CFG%d_REG" % index,
               "(DR_REG_LP_SYS_BASE + " + off + ")")
    define(lp, "LP_SYSTEM_REG_LINK_ADDR_AON_S", "0")
    define(lp, "LP_SYSTEM_REG_BRANCH_LINK_LENGTH_AON_S", "20")
    pau = SOC + "pau_reg.h"
    for name, val in (("START", 3), ("START_MAC", 9), ("SEL_MAC", 11),
                      ("ETM_BUSY_CAUSE", 20)):
        define(pau, "PAU_" + name + "_S", str(val))
    for name in ("START", "START_MAC", "ETM_START_0", "ETM_START_1",
                 "ETM_START_2", "ETM_START_3"):
        contains(pau, "/** PAU_" + name + " : WT;")
    contains(HAL + "include/hal/pau_ll.h", "reg_regdma_sys_clk_en = 0")
    contains(HAL + "include/hal/pau_ll.h", "reg_regdma_rst_en = 1")
    contains(HAL + "pau_hal.c", "lp_sys_ll_set_pau_link_addr")
    contains("components/hal/esp32s31/include/hal/lp_sys_ll.h",
             "LP_SYS.backup_dma_cfg2.link_addr_aon = addr")
    phy = "components/esp_hw_support/lowpower/port/esp32s31/sleep_phy.c"
    for target in ("MODEM_LPCON_CLK_CONF_REG", "I2C_ANA_MST_ANA_CONF0_REG",
                   "I2C_ANA_MST_I2C_BURST_CONF_REG", "PMU_RF_PWR_REG"):
        require(re.search(r"REGDMA_LINK_WRITE_INIT[^\n]*" + target, files[phy]), target)
    print("S31_PAU_SOURCE_AUDIT_PASS", len(files), "files")
    print("PAU clock/reset at HP +0x80; link head at LP_SYS +0x15c")
    print("No clock gate, reset, link-head or start state measured.")
    print("PAU_EXCLUSION_NOT_ESTABLISHED; NO HARDWARE ACCESS AUTHORIZED")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: wifi-pau-source-audit.py ESP_IDF_GIT_REPO")
    main(pathlib.Path(sys.argv[1]))
