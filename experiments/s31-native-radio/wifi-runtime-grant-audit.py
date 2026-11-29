#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline admission evidence audit. Never authorizes writes or RF activity."""
import argparse
import hashlib
import pathlib
import re

PINS = {
    "phy-pmu-sources-05": "d275f7f9e17cb6d88a1bff5256d5a4a9b6b1e9e9fbfc496b5253b8a9b8a043ed",
    "phy-adc-clocks-10": "52017f3a434595bc7e4a13a94dda303f99defc4a032fbb53c4eec6d1853bcc77",
    "phy-regi2c-sources-11": "72877442e88e960e6c5918a0b1e09fa1c00e6428320bbf120ea4dafb838a6771",
}
DISABLED = ("DEVMEM", "DEBUG_FS", "MODULES", "OF_DYNAMIC", "OF_OVERLAY",
            "IIO", "BT", "REMOTEPROC", "UIO", "KEXEC", "CPU_IDLE")
ENABLED = ("SMP", "MMU", "PM_SLEEP", "ESP32S31_WIFI_IRQ")
FIELDS = ("idle_baseline", "lp_pwr0", "lp_wakeup", "lp_ctrl", "lp_waiti",
          "lp_stall_ready", "lp_force_stall", "lp_clk_force", "devmem")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def verify_sources(root):
    files = {}
    for folder, digest in PINS.items():
        pin = root / folder
        manifest = (pin / "sources.tsv").read_bytes()
        require(hashlib.sha256(manifest).hexdigest() == digest, folder)
        for row in manifest.decode().splitlines():
            blob, sha, rel = row.split("\t")
            data = (pin / rel).read_bytes()
            require(hashlib.sha256(data).hexdigest() == sha, rel)
            header = b"blob " + str(len(data)).encode() + b"\0"
            require(hashlib.sha1(header + data).hexdigest() == blob, rel)
            files[rel] = data.decode()

    def check(suffix, name, value):
        sources = [v for k, v in files.items() if k.endswith(suffix)]
        require(len(sources) == 1, suffix)
        pat = r"(?m)^#define\s+" + name + r"\s+" + re.escape(value) + r"(?:\s|$)"
        require(re.search(pat, sources[0]), name)

    pmu = "/pmu_reg.h"
    check(pmu, "PMU_LP_CPU_PWR0_REG", "(DR_REG_PMU_BASE + 0x1ac)")
    check(pmu, "PMU_LP_CPU_PWR1_REG", "(DR_REG_PMU_BASE + 0x1b0)")
    check(pmu, "PMU_LP_CPU_PWR2_REG", "(DR_REG_PMU_BASE + 0x1b4)")
    for name, value in (("WAITI_RDY", 0), ("STALL_RDY", 1),
                        ("FORCE_STALL", 18), ("SLEEP_REQ", 31)):
        check(pmu, "PMU_LP_CPU_" + name + "_S", str(value))
    lp = "/lp_peri_clkrst_reg.h"
    check(lp, "LP_PERICLKRST_CPU_CTRL_REG", "(DR_REG_LP_PERICLKRST_BASE + 0x4)")
    check(lp, "LP_PERICLKRST_LP_CORE_CLK_FORCE_ON_S", "30")
    check(lp, "LP_PERICLKRST_LP_CORE_RST_EN_S", "31")
    ana = "/i2c_ana_mst_reg.h"
    for name, value in (("I2C0_BUSY", 25), ("I2C1_BUSY", 25),
                        ("I2C_MST0_BURST_ERR_FLAG", 1),
                        ("I2C_MST1_BURST_ERR_FLAG", 2),
                        ("ARBITER_DIS", 11)):
        check(ana, "I2C_ANA_MST_" + name + "_S", str(value))
    print("PINNED_REGISTER_AUDIT_PASS", len(files), "files")


def config_state(text):
    values = {}
    for line in text.splitlines():
        enabled = re.fullmatch(r"CONFIG_(\w+)=(.*)", line)
        disabled = re.fullmatch(r"# CONFIG_(\w+) is not set", line)
        if enabled:
            name, value = enabled.groups()
        elif disabled:
            name, value = disabled[1], "n"
        else:
            continue
        require(name not in values, "duplicate CONFIG_" + name)
        values[name] = value
    require(all(values.get(k) == "y" for k in ENABLED),
            "mandatory feature missing")
    require(all(values.get(k) in ("n", "y") for k in ("DEVMEM", "DEBUG_FS")),
            "DEVMEM or DEBUG_FS not explicitly present")
    return values, [k for k in DISABLED if values.get(k, "n") != "n"]


def observation(text, cfg):
    lines = [line for line in text.splitlines() if line.startswith("idle_baseline=")]
    require(len(lines) >= 3, "fewer than three independent observations")
    require(len(set(lines)) == 1, "observation drift")
    require("S31_RUNTIME_AUDIT_PASS " + lines[0] in text.splitlines(),
            "missing matching audit completion marker")
    require("S31_OWNER_PM_VETO_PASS" in text.splitlines(), "missing PM veto")
    require("S31_OWNER_CLEAN_DETACH_PASS" in text.splitlines(), "missing detach")
    pairs = [part.split("=", 1) for part in lines[0].split()]
    require(len(pairs) == len(FIELDS) and tuple(p[0] for p in pairs) == FIELDS,
            "unexpected observation format")
    raw = dict(pairs)
    require(all(re.fullmatch(r"[0-9a-f]{8}", raw[k])
                for k in ("lp_pwr0", "lp_wakeup", "lp_ctrl")), "invalid raw register")
    for k in FIELDS:
        if k not in ("lp_pwr0", "lp_wakeup", "lp_ctrl"):
            require(raw[k] in ("0", "1"), "invalid boolean " + k)
    pwr0, wake, ctrl = (int(raw[k], 16) for k in ("lp_pwr0", "lp_wakeup", "lp_ctrl"))
    require(all(x != 0xffffffff for x in (pwr0, wake, ctrl)), "invalid all-ones register")
    for k, v in (("lp_waiti", pwr0 & 1), ("lp_stall_ready", pwr0 & 2),
                 ("lp_force_stall", pwr0 & (1 << 18)),
                 ("lp_clk_force", ctrl & (1 << 30))):
        require(int(raw[k]) == bool(v), "decoded field mismatch " + k)
    require(raw["idle_baseline"] == "1", "baseline not verified")
    require(int(raw["devmem"]) == (cfg["DEVMEM"] == "y"),
            "runtime DEVMEM disagrees with supplied config")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=pathlib.Path, required=True)
    parser.add_argument("--config", type=pathlib.Path, required=True)
    parser.add_argument("--log", type=pathlib.Path)
    args = parser.parse_args()
    verify_sources(args.sources)
    cfg, blockers = config_state(args.config.read_text())
    print("RESTRICTED_CONFIG", "BLOCKED " + ",".join(blockers) if blockers else "PASS")
    if args.log:
        sample = observation(args.log.read_text(), cfg)
        print("RUNTIME_OBSERVATION_PASS", sample)
        if sample["lp_force_stall"] != "1" or sample["lp_stall_ready"] != "1":
            print("LP_EXCLUSION_NOT_ESTABLISHED")
        if sample["lp_wakeup"] != "00000000":
            print("LP_WAKEUP_ENABLED")
    else:
        print("RUNTIME_OBSERVATION_NOT_PROVIDED")
    # These inputs cannot prove a durable LP/firmware grant, autonomous
    # analog/SAR exclusion, or stable quiet during teardown.
    print("RUNTIME_GRANT_NOT_ESTABLISHED; NO HARDWARE ACCESS AUTHORIZED")


if __name__ == "__main__":
    main()
