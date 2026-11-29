#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Usage: build-radio-phy-service.sh WIFI_RESEARCH_DIR CROSS_PREFIX NEW_OUTPUT_DIR
set -eu
export LC_ALL=C
test "$#" = 3
src=$(realpath "$(dirname "$0")")
research=$(realpath "$1")
sdk=$research/nonrom-sources/components
clock=$research/codex-phy-services-01/clock-evidence/components
soc=soc/esp32s31/include
prefix=$2
case "$prefix" in */*) prefix="$(realpath "$(dirname "$prefix")")/$(basename "$prefix")";; esac

check_blob() { test "$(git hash-object "$1")" = "$2"; }
check_blob "$sdk/esp_phy/src/lib_printf.c" 4a97ae2bae20b524c972fbdc2cba85a6caf4e539
check_blob "$sdk/esp_phy/src/phy_init.c" dc2dbf0dccf9f2bfd6c58171a7a13aaaf4523b12
check_blob "$sdk/esp_hw_support/port/esp32s31/rtc_clk.c" 86afd68dd73ad81aed81f2b07f02133fd53620a0
check_blob "$clock/esp_hw_support/port/esp32s31/include/soc/rtc.h" 7d0dadb89f06f2a7470b38b3cff43bad95455206
check_blob "$clock/esp_hal_clock/esp32s31/include/hal/clk_tree_ll.h" a8d8839e49a45940bc4a6ca6beaf672bee89733a
check_blob "$clock/$soc/soc/clk_tree_defs.h" 6168f2d30f538d7df1cf1f4c64e62fc6f899c41d
check_blob "$sdk/$soc/soc/soc_caps.h" 53e2aec61a3cc50356e52696e5dca0dc40c00f71

umask 077
mkdir "$3"
cd "$3"
ulimit -c 0
set -- -std=c11 -Wall -Wextra -Werror -Wformat=2 -pthread \
    "$src/radio-phy-service.c" "$src/test-radio-phy-service.c"
cc -O2 "$@" -o host-test
timeout 15 ./host-test
cc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all \
    -fno-omit-frame-pointer -fno-pie -no-pie "$@" -o host-sanitized
ASAN_OPTIONS=detect_leaks=0 timeout 15 ./host-sanitized
set -- -march=rv32imafc -mabi=ilp32f -O2 "$@"
"${prefix}gcc" -static "$@" -o test-rv32
"${prefix}readelf" -h test-rv32 > attributes.txt
grep -q 'Class:.*ELF32' attributes.txt
grep -q 'Machine:.*RISC-V' attributes.txt
grep -q 'single-float ABI' attributes.txt

# Compile the actual pinned enum with the target compiler. Redeclaration
# checks C type compatibility with the service as well as the numeric value.
"${prefix}gcc" -std=c11 -march=rv32imafc -mabi=ilp32f -Werror -I"$src" \
    -I"$clock/$soc" -I"$sdk/$soc" -x c -c -o clock-abi.o - <<'C'
#include "soc/clk_tree_defs.h"
#include "radio-phy-service.h"
extern soc_xtal_freq_t rtc_clk_xtal_freq_get(void);
_Static_assert(SOC_XTAL_FREQ_40M == 40, "expected MHz enum");
_Static_assert(sizeof(soc_xtal_freq_t) == 4, "expected RV32 word");
C
echo S31_PHY_SERVICES_RV32_COMPILE_PASS
