#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile pinned SDK init data offline. Fixtures are not RF power settings."""
import argparse
import hashlib
import pathlib
import subprocess

home = pathlib.Path.home()
root = home / "deps/s31-research/wifi-first-20261127"
data = root / "phy-init-sources/components/esp_phy/esp32s31"
public = root / "phy-resource-sources-02/components/esp_phy/include"
pins = {
    data / "phy_init_data.c": "03176e75102562df905e7ec342860ddd120443c2bff043f06d66faef4285b217",
    data / "include/phy_init_data.h": "0af584fae38e095c7c55902675bf90be8dc54ab1c0f060c61ebef287526be572",
    public / "esp_phy_init.h": "c872f340de7a88f306d8bca90697b03f86834c956ab13b1b3893294e12cf95f9",
}
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--out", type=pathlib.Path, required=True)
out = p.parse_args().out.resolve()
for path, digest in pins.items():
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise SystemExit("pin mismatch " + str(path))
out.mkdir(mode=0o700, parents=True, exist_ok=False)
inc = out / "include"
for sub in ("soc", "esp_private"):
    (inc / sub).mkdir(parents=True, exist_ok=True)
# Dependency-only shims for data-only compilation: retention code excluded.
for name in ("esp_attr.h", "esp_check.h", "esp_private/phy.h"):
    (inc / name).write_text("#pragma once\n")
(inc / "esp_err.h").write_text("#pragma once\ntypedef int esp_err_t;\n")
(inc / "soc/soc_caps.h").write_text("#pragma once\n#define SOC_PM_MODEM_RETENTION_BY_REGDMA 1\n")
(inc / "sdkconfig.h").write_text(
    "#pragma once\n#define CONFIG_IDF_TARGET_ESP32S31 1\n"
    "#define CONFIG_IDF_TARGET_ESP32C5 0\n"
    "#define CONFIG_ESP_PHY_MULTIPLE_INIT_DATA_BIN 0\n"
    "#define CONFIG_MAC_BB_PD 0\n")
prefix = str(home / "toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-")
common = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-fdata-sections",
          "-I" + str(inc), "-I" + str(data / "include"), "-I" + str(public)]
outputs = {}
for power in (0, 10, 20):
    for name, tool, flags, objcopy, nm in (
        ("host", "cc", [], "objcopy", "nm"),
        ("rv32", prefix + "gcc", ["-march=rv32imafc", "-mabi=ilp32f"],
         prefix + "objcopy", prefix + "nm"),
    ):
        obj = out / f"{name}-{power}.o"
        blob = out / f"{name}-{power}.bin"
        subprocess.run([tool, *flags, *common, f"-DCONFIG_ESP_PHY_MAX_TX_POWER={power}",
                        "-c", str(data / "phy_init_data.c"), "-o", str(obj)], check=True)
        if subprocess.check_output([nm, "-u", str(obj)]).strip():
            raise SystemExit("unexpected undefined symbols")
        subprocess.run([objcopy, "-O", "binary", "-j", ".rodata.phy_init_data",
                        str(obj), str(blob)], check=True)
        raw = blob.read_bytes()
        if len(raw) != 128 or raw[:2] != bytes([1, 0]) or raw[-1] != 0x51:
            raise SystemExit("unexpected init data layout")
        if name == "host":
            outputs[power] = raw
        elif raw != outputs[power]:
            raise SystemExit("host/RV32 data mismatch")
    print("S31_PHY_INIT_DATA_FIXTURE_PASS", power, hashlib.sha256(outputs[power]).hexdigest())
changed = {i for i in range(128) if len({v[i] for v in outputs.values()}) != 1}
if changed != set(range(2, 20)):
    raise SystemExit("unexpected power-sensitive byte range")
if any(a > b or b > c for a, b, c in zip(outputs[0], outputs[10], outputs[20])):
    raise SystemExit("unexpected clamp behavior")
print("S31_PHY_INIT_DATA_HOST_RV32_MATCH 3/3 bytes=128 power_sensitive=18")
print("NO RF POWER PROFILE SELECTED; VENDOR_EXECUTION_ALLOWED=false")
