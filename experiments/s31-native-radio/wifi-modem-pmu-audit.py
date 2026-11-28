#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify S31 PMU diagnostic register sources; no hardware access."""
import hashlib
import pathlib
import re

root = pathlib.Path.home() / "deps/s31-research/wifi-first-20261127"
pins = root / "phy-pmu-sources-05"
manifest = (pins / "sources.tsv").read_bytes()
assert hashlib.sha256(manifest).hexdigest() == "d275f7f9e17cb6d88a1bff5256d5a4a9b6b1e9e9fbfc496b5253b8a9b8a043ed"
files = {}
for row in manifest.decode().splitlines():
    blob, sha, rel = row.split("\t")
    data = (pins / rel).read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha, rel
    assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == blob, rel
    files[rel] = data.decode()
def source(suffix):
    match = [s for p,s in files.items() if p.endswith(suffix)]
    assert len(match) == 1, suffix
    return match[0]
def define(src, name, value):
    assert re.search(r"(?m)^#define\s+" + re.escape(name) + r"\s+" + re.escape(value) + r"(?:\s|$)", src), name
pmu = source("/pmu_reg.h")
for name, offset in (("HP_ACTIVE_DIG_POWER", "0x0"), ("POWER_PD_MODEM_PWR_CNTL", "0x128"),
                     ("POWER_PD_MODEM_TOP_CNTL", "0x134"), ("MAIN_STATE", "0x1c0"),
                     ("PWR_STATE", "0x1c4"), ("CLK_STATE0", "0x1c8"), ("CLK_STATE3", "0x1d4")):
    define(pmu, "PMU_" + name + "_REG", "(DR_REG_PMU_BASE + " + offset + ")")
for domain in ("PWR", "TOP"):
    for bit, field in enumerate(("RESET", "ISO", "PU", "NO_RESET", "NO_ISO", "PD")):
        define(pmu, "PMU_FORCE_MODEM_" + domain + "_" + field + "_S", str(bit))
define(pmu, "PMU_HP_ACTIVE_PD_MODEM_TOP_PD_EN_S", "27")
define(pmu, "PMU_HP_ACTIVE_PD_MODEM_PWR_PD_EN_S", "30")
for name, bit in (("MAIN_CUR_ST_STATE", 25), ("MAIN_TAR_ST_STATE", 18), ("HP_PWR_ST_STATE", 23)):
    define(pmu, "PMU_PMU_" + name + "_S", str(bit))
define(pmu, "PMU_STABLE_XPD_PLL_STATE_S", "16")
base = root / "phy-register-sources-03/components/soc/esp32s31/register/soc/reg_base.h"
assert hashlib.sha256(base.read_bytes()).hexdigest() == "24a0c98ca63b042ed32d42c5566b979d412e04ec7b1b9d305bb7addc12577f9d"
define(base.read_text(), "DR_REG_PMU_BASE", "0x20704000")
init = source("/pmu_init.c")
for fn in ("power_up", "no_reset", "no_isolate", "power_down", "isolate", "reset"):
    assert re.search(r"pmu_ll_hp_set_power_force_" + fn + r"\s*\(ctx->hal->dev, pmu_hp_domains\[idx\], false\)", init), fn
print("S31_MODEM_PMU_PINNED_AUDIT_PASS", len(files) + 1, "files")
print("FORCE_POLICY_NOT_PHYSICAL_TELEMETRY; NO_WRITES")
