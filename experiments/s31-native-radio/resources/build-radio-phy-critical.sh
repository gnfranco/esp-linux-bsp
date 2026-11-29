#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# CPU-only preflight and offline override of pinned vendor closure.
# Usage: build-radio-phy-critical.sh RESEARCH_DIR CROSS_PREFIX NEW_OUTPUT_DIR
set -eu
export LC_ALL=C
test "$#" = 3
src=$(realpath "$(dirname "$0")")
research=$(realpath "$1")
prefix=$2
case "$prefix" in */*) prefix="$(realpath "$(dirname "$prefix")")/$(basename "$prefix")";; esac
closure=$research/codex-phy-entry-02/supervisor/closure.o
caller=$research/nonrom-sources/components/esp_phy/src/phy_init.c
echo "e62a60970c29473554ea709030bdf8d88e954f50b270d16fc5876b48d812c7a1  $closure" | sha256sum -c -
echo "8743914fc5303075f04a926f4fe64465c9fdb4d903800594d620e1536bde901d  $caller" | sha256sum -c -
umask 077
mkdir "$3"
cd "$3"
ulimit -c 0
set -- -std=c11 -Wall -Wextra -Werror -pthread "$src/radio-phy-service.c" "$src/radio-phy-critical.c" "$src/test-radio-phy-critical.c"
cc -O2 "$@" -o host
timeout 20 ./host
cc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie "$@" -o host-san
ASAN_OPTIONS=detect_leaks=0 timeout 20 ./host-san
"${prefix}gcc" -march=rv32imafc -mabi=ilp32f -Os -static -ffunction-sections -fdata-sections -Wl,--gc-sections "$@" -o test-rv32
"${prefix}readelf" -h test-rv32 > elf.txt
grep -q 'Class:.*ELF32' elf.txt
grep -q 'Machine:.*RISC-V' elf.txt
grep -q 'single-float ABI' elf.txt
"${prefix}nm" test-rv32 > symbols.txt
test -z "$("${prefix}nm" -u test-rv32)"
if grep -Eq 'register_chipv7_phy|phy_close_rf' symbols.txt; then exit 1; fi
for f in phy_enter_critical phy_exit_critical phy_i2c_enter_critical phy_i2c_exit_critical; do
    grep -Eq " T $f$" symbols.txt
done
"${prefix}strip" -o test-rv32-stripped test-rv32
gzip -n -9 -c test-rv32-stripped > test-rv32.gz
for f in radio-phy-critical radio-phy-service; do
    "${prefix}gcc" -march=rv32imafc -mabi=ilp32f -std=c11 -O2 -Wall -Wextra -Werror -pthread -ffunction-sections -fdata-sections -c "$src/$f.c" -o "$f.o"
done
"${prefix}ld" -m elf32lriscv -r --no-relax -o closure-overridden.o "$closure" radio-phy-critical.o radio-phy-service.o
"${prefix}nm" -S closure-overridden.o > closure-symbols.txt
"${prefix}objdump" -r closure-overridden.o > closure-relocations.txt
for f in phy_enter_critical phy_exit_critical phy_i2c_enter_critical phy_i2c_exit_critical; do
    grep -Eq " T $f$" closure-symbols.txt
done
for f in phy_i2c_enter_critical phy_i2c_exit_critical; do
    test "$(grep -Ec "R_RISCV_CALL(_PLT)?[[:space:]]+$f$" closure-relocations.txt)" = 4
done
sha256sum test-rv32.gz closure-overridden.o
echo S31_PHY_CRITICAL_OVERRIDE_PASS
echo RF_EXECUTION_ALLOWED=false
