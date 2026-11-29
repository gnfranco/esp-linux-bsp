#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build a CPU-only ABI test against the pinned SDK header and leaf."""
import argparse
import hashlib
import pathlib
import re
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--home", type=pathlib.Path, default=pathlib.Path.home())
parser.add_argument("--output", type=pathlib.Path, required=True)
args = parser.parse_args()
home = args.home.resolve()
out = args.output.resolve()
out.mkdir(mode=0o700, parents=True, exist_ok=False)
base = home / "deps/s31-research/wifi-first-20261127"
src = pathlib.Path(__file__).resolve().parent
header = base / "phy-resource-sources-02/components/esp_phy/include/esp_phy_init.h"
private = base / "codex-phy-entry-02/supervisor/components/esp_phy/include/esp_private/phy.h"
archive = home / "deps/s31-radio-v6.1.1/esp-phy-lib/esp32s31/libphy.a"
for path, pin in (
    (header, "c872f340de7a88f306d8bca90697b03f86834c956ab13b1b3893294e12cf95f9"),
    (private, "8c6ebdc8cf88b1d05dfd85c53c291a89a0d0b16b0cd90db9cc1eadfc08add4fd"),
    (archive, "116c7c3a55e2ddfd7937edad2667b5d64717f1967519a0201ca6354246f0b1a2"),
):
    if hashlib.sha256(path.read_bytes()).hexdigest() != pin:
        raise SystemExit("FAIL pin " + str(path))
inc = out / "include"
inc.mkdir()
(inc / "esp_err.h").write_text("#pragma once\ntypedef int esp_err_t;\n")
(inc / "sdkconfig.h").write_text("#pragma once\n#define CONFIG_IDF_TARGET_ESP32S31 1\n#define CONFIG_IDF_TARGET_ESP32C5 0\n#define CONFIG_ESP_PHY_MULTIPLE_INIT_DATA_BIN 0\n")
# Extract just the exact private declaration; rename to the recording double.
decl = re.search(r"(?m)^int register_chipv7_phy\([^;]+\);", private.read_text())[0]
decl = decl.replace("register_chipv7_phy", "s31_calibration_recording_double", 1)
(inc / "cal-abi-recording.h").write_text(
    "#pragma once\n#include \"esp_phy_init.h\"\n" + decl + "\n"
    "struct s31_recording {\n"
    " unsigned calls; const esp_phy_init_data_t *init;\n"
    " esp_phy_calibration_data_t *cal; esp_phy_calibration_mode_t mode;\n"
    " bool input_valid, cal_zero_except_mac;\n};\n"
    "extern struct s31_recording s31_record;\nvoid s31_record_reset(int result);\n"
)
common = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(inc),
          "-I" + str(header.parent), str(src / "phy-cal-abi-preflight.c"),
          str(src / "phy-cal-abi-recording.c")]
for name, opts in (
    ("host", ["-O2"]),
    ("sanitized", ["-O1", "-g", "-fsanitize=address,undefined",
                   "-fno-omit-frame-pointer", "-no-pie"]),
):
    subprocess.run(["cc", *opts, *common, "-o", str(out / name)], check=True)
    subprocess.run([str(out / name)], check=True)
prefix = str(home / "toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-")
elf = out / "cal-abi-rv32"
subprocess.run([prefix + "gcc", "-march=rv32imafc", "-mabi=ilp32f", "-Os",
                "-ffunction-sections", "-fdata-sections", "-static",
                "-Wl,--gc-sections,--no-relax", "-DS31_ACTUAL_VERSION_LEAF",
                *common, str(archive), "-Wl,-Map=" + str(out / "cal-abi.map"),
                "-o", str(elf)], check=True)
def get(tool, *opts):
    return subprocess.check_output([prefix + tool, *opts, str(elf)], text=True)
eh = get("readelf", "-h")
symbols = get("nm")
dis = get("objdump", "-d", "--disassemble=phy_get_rf_cal_version")
if not all(x in eh for x in ("ELF32", "RISC-V", "single-float ABI")):
    raise SystemExit("FAIL ELF ABI")
if get("nm", "-u").strip() or re.search(r"\b(register_chipv7_phy|phy_close_rf)\b", symbols):
    raise SystemExit("FAIL forbidden or unresolved symbols")
if not re.search(r"06600513\s+li\s+a0,102", dis) or not re.search(r"8082\s+ret", dis):
    raise SystemExit("FAIL version leaf")
if not re.search(r"\bT s31_calibration_recording_double\b", symbols):
    raise SystemExit("FAIL recording double")
(out / "version.dis").write_text(dis)
subprocess.run([prefix + "strip", "-o", str(out / "cal-abi-rv32-stripped"), str(elf)], check=True)
print("S31_PHY_CAL_ABI_BUILD_PASS", hashlib.sha256(elf.read_bytes()).hexdigest())
print("RF_ENTRY_NOT_LINKED; TARGET_EXECUTION_NOT_PERFORMED")
