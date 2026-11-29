#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Test the exact kernel PMU transition bit predicate; no hardware."""
import pathlib
import re
import subprocess
import sys
import tempfile

if len(sys.argv) != 2:
    raise SystemExit("usage: test-wifi-pau-transition.py LINUX_SOURCE_TREE")
source = (pathlib.Path(sys.argv[1]) / "drivers/soc/esp32s31-wifi-irq.c").read_text()
names = ("S31_PMU_ACTIVE_BACKUP_EN", "S31_PMU_MODEM_BACKUP_EN",
         "S31_PMU_SLEEP_BACKUP_EN")
definitions = "\n".join(re.search(r"(?m)^#define\s+" + name + r"[^\n]*", source)[0]
                        for name in names)
struct = re.search(r"struct s31_pau_sample \{[^}]*\};", source)[0]
function = re.search(r"static bool s31_pau_transition_enabled\([^}]*\}", source)[0]
test = r"""
int main(void)
{
    struct s31_pau_sample v = {};
    unsigned int field, bit, total = 0;
    const u32 masks[] = {0x60001800, 0x20000800, 0xc0003000};
    for (field = 0; field < 3; field++) {
        for (bit = 0; bit < 32; bit++) {
            v = (struct s31_pau_sample){};
            u32 *word[] = {&v.active, &v.modem, &v.sleep};
            *word[field] = BIT(bit);
            assert(s31_pau_transition_enabled(&v) == !!(masks[field] & BIT(bit)));
            total++;
        }
    }
    v = (struct s31_pau_sample){.ctrl=3, .state=0xffffffff};
    assert(!s31_pau_transition_enabled(&v));
    printf("PASS: %u single-bit transition cases; ctrl/state do not imply transition enable\n", total);
    return 0;
}
"""
headers = """#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
typedef uint32_t u32;
#define BIT(n) (UINT32_C(1) << (n))
"""
with tempfile.TemporaryDirectory(prefix="s31-pau-test-") as tmp:
    path = pathlib.Path(tmp)
    (path / "test.c").write_text(headers + definitions + "\n" + struct + "\n" + function + "\n" + test)
    for opts in (["-O2"], ["-O1", "-g", "-fsanitize=address,undefined",
                          "-fno-omit-frame-pointer", "-no-pie"]):
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        *opts, str(path / "test.c"), "-o", str(path / "test")],
                       check=True)
        subprocess.run([str(path / "test")], check=True)
