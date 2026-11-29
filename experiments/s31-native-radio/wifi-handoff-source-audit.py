#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify the fixed endpoint map and separate status/control semantics."""
import hashlib
import pathlib
import subprocess
import sys

REV = "08e0d30a74ad0bfd5a34933142b80f45619ee410"
SOC = "components/soc/esp32s31/register/soc/"
PINS = {
    "lp_clkrst_reg.h": "0f545692ddb5bc4fd5fee64752871425cd0012090ee203701978bb654874f211",
    "lp_pwr_reg.h": "63a88d6147108059d22a858422d1f94ce987458998064bd041a84b7a0d9ad900",
    "lp_system_reg.h": "039f3391c37cec8580615795080e26dfa26219ab1d9f00faecbb574f9f474992",
    "pau_reg.h": "722279920e9d5b9738e0aafd50667db21ea88059e6348ae1ecd4db86ef6b4722",
    "reg_base.h": "24a0c98ca63b042ed32d42c5566b979d412e04ec7b1b9d305bb7addc12577f9d",
}


def main(repo):
    files = {}
    for name, digest in PINS.items():
        data = subprocess.check_output(["git", "-C", str(repo), "show", REV + ":" + SOC + name])
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("pin mismatch " + name)
        files[name] = data.decode()
    checks = {
        "reg_base.h": (
            "DR_REG_LP_SYS_BASE                        0x20700000",
            "DR_REG_PAU_BASE                           0x20341000",
            "DR_REG_LP_PWR_REG_BASE                    0x20804000",
        ),
        "lp_system_reg.h": (
            "LP_SYSTEM_REG_VER_DATE_REG (DR_REG_LP_SYS_BASE + 0x0)",
            "default: 539298083",
            "LP_SYSTEM_REG_LP_CORE_DISABLE : R/W; bitpos: [0]",
            "LP_SYSTEM_REG_SYS_SW_RST : WT; bitpos: [1]",
            "LP_SYSTEM_REG_LP_CORE_ETM_WAKEUP_FLAG_CLR : WT; bitpos: [29]",
            "LP_SYSTEM_REG_LP_CORE_ETM_WAKEUP_FLAG : R/WTC/SS; bitpos: [30]",
            "LP_SYSTEM_REG_BACKUP_DMA_CFG2_REG (DR_REG_LP_SYS_BASE + 0x15c)",
        ),
        "pau_reg.h": (
            "PAU_DATE_REG (DR_REG_PAU_BASE + 0x3fc)",
            "default: 36737360",
            "PAU_START : WT; bitpos: [3]",
            "PAU_START_MAC : WT; bitpos: [9]",
            "PAU_ETM_BUSY_CAUSE : RO; bitpos: [23:20]",
            "PAU_CURRENT_LINK_ADDR : RO; bitpos: [31:0]",
        ),
        "lp_pwr_reg.h": (
            "LP_PWR_VER_DATE_REG (DR_REG_LP_PWR_BASE + 0xa4)",
            "default: 2426648",
            "LP_PWR_LPCPU_IN_POWER_ON : RO; bitpos: [4]",
            "1:lpcpu stall not ready",
            "0:lpcpu stall ready",
            "LP_PWR_LPCPU_SW_SLEEP_REQ : WT; bitpos: [0]",
            "LP_PWR_LPCPU_SW_WAKEUP_REQ : WT; bitpos: [1]",
        ),
    }
    for name, strings in checks.items():
        for string in strings:
            if string not in files[name]:
                raise ValueError("missing contract " + name + ": " + string)
    print("S31_HANDOFF_SOURCE_AUDIT_PASS", len(files), "files")
    print("LP_SYS disable shares a word with reset and wake-flag triggers; no blind RMW.")
    print("LP_PWR STALL_RDY is documented active-low, distinct from PMU bit.")
    print("PAU start and ETM start are triggers, not busy predicates.")
    print("Source identity is not proof of endpoint reachability or external grant.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: wifi-handoff-source-audit.py ESP_IDF_GIT_REPO")
    main(pathlib.Path(sys.argv[1]))
