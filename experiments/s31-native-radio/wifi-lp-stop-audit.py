#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify the pinned LP-core stop/reset contract; no device access."""
import hashlib
import pathlib
import re
import subprocess
import sys

REV = "08e0d30a74ad0bfd5a34933142b80f45619ee410"
LP = "components/ulp/lp_core/lp_core.c"
HAL = "components/hal/esp32s31/include/hal/lp_core_ll.h"
PMU = "components/soc/esp32s31/register/soc/pmu_reg.h"
CLK = "components/soc/esp32s31/register/soc/lp_peri_clkrst_reg.h"
PINS = {
    LP: ("bd63e7157938f9d63b6a786ee36474a40d9a54dd", "73ab216e867322b83fd06bfb6923acec072a0c77c2535a6cb600f05f4c2134a8"),
    HAL: ("351e28a290028eccb1824ea2d944a50c63ee4d25", "2d740ed42d5c0720c8aab4bbb6730fcbf91cba009f3a4ccede14fd876b7f24a6"),
    PMU: ("b143653cc9f64474f82518ec7bcff67cf67f8172", "b1a04a306b9d7ee908e2f7b083d42b7a634f8687b6ee034cfe6f54f385e0d816"),
    CLK: ("22479b7982182898215c0890b7a8d9338f15e0e5", "01c0a0541a373bf3aef7f456d4eabb1b496094fb3c83b79c9f0cde4b68ee0205"),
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

    def body(path, name):
        pattern = r"(?m)^(?:static inline )?void " + name + r"\([^\n]*\)\s*\{([\s\S]*?)^\}"
        return re.search(pattern, files[path], re.M)[1]

    stop = body(LP, "ulp_lp_core_stop")
    require(stop.index("lp_core_ll_set_wakeup_source(0)") <
            stop.index("ulp_lp_core_sleep_start()"), "stop sequence")
    require("lp_core_ll_request_sleep()" in body(LP, "ulp_lp_core_sleep_start"), "sleep request")
    require("PMU.lp_ext.pwr1.sleep_req = 1;" in body(HAL, "lp_core_ll_request_sleep"), "PMU trigger")
    require("PMU.lp_ext.pwr2.wakeup_en = flags;" in body(HAL, "lp_core_ll_set_wakeup_source"), "wakeup mask")
    reset = body(HAL, "lp_core_ll_reset_register")
    require(reset.index("lp_core_rst_en = 1") < reset.index("lp_core_rst_en = 0"), "reset pulse")
    for path, name, access, bit in (
        (PMU, "PMU_LP_CPU_WAITI_RDY", "RO", 0),
        (PMU, "PMU_LP_CPU_STALL_RDY", "RO", 1),
        (PMU, "PMU_LP_CPU_FORCE_STALL", "R/W", 18),
        (PMU, "PMU_LP_CPU_SLEEP_REQ", "WT", 31),
        (CLK, "LP_PERICLKRST_LP_CORE_RST_EN", "WT", 31),
        (CLK, "LP_PERICLKRST_LP_CORE_CLK_FORCE_ON", "R/W", 30),
    ):
        require(f"/** {name} : {access}; bitpos: [{bit}]" in files[path], name)
    print("S31_LP_STOP_SOURCE_AUDIT_PASS", len(files), "files")
    print("SDK stop masks wakeup and triggers sleep; reset is a pulse.")
    print("FORCE_STALL and STALL_RDY exist; their drain semantics are unspecified here.")
    print("LP_EXCLUSION_NOT_ESTABLISHED; NO HARDWARE WRITES")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: wifi-lp-stop-audit.py ESP_IDF_GIT_REPO")
    main(pathlib.Path(sys.argv[1]))
