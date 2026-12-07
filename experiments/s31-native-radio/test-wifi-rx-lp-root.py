#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile the exact D70-B collector and opt-in dispatch against simulated reads."""
from pathlib import Path
import subprocess
import sys
import tempfile

source = (Path(sys.argv[1]) / "drivers/soc/esp32s31-wifi-irq.c").read_text()
definitions = source[source.index("#define S31_LP_AON_ROOT_CLK_CONF"):
                     source.index("struct s31_mac_rx_window {")]
collector = source[source.index("static void s31_rx_lp_root_capture("):
                   source.index("/* The exact D70-B native policy")]
dispatch = source[source.index("\tif (p->worker_mac_on_rx_lp_root)"):
                  source.index("\n\ts31_rx_timg_capture(rc, sample, fe, route, gate);")]
prefix = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint32_t u32;
typedef int64_t ktime_t;
typedef int64_t s64;
typedef uint64_t u64;
#define __iomem
#define U32_MAX UINT32_MAX
#define ARRAY_SIZE(x) (sizeof(x) / sizeof((x)[0]))
#define S31_RX_PHY_WORDS 17
struct s31_icg_bench { int *lp_aon; char *pmu; };
struct s31_prepared_bench {
    struct s31_icg_bench *b;
    bool worker_mac_on_rx_lp_root;
};
struct s31_rc_trial { struct s31_prepared_bench *p; };
static unsigned guards, reads, lose_guard, fail_read, invalid_read, drift_read;
static int aon;
static char pmu[0x400];
static bool s31_rx_lp_route_guard(struct s31_rc_trial *rc, u32 fe)
{
    assert(rc && fe == 7);
    return ++guards != lose_guard;
}
static int regmap_read(int *map, unsigned offset, u32 *word)
{
    assert(map == &aon && (reads % 3 == 0 ? offset == 0 : reads % 3 == 1 && offset == 4));
    ++reads;
    *word = reads == invalid_read ? U32_MAX : (offset ? 0x200 : 0x04000000);
    *word ^= reads == drift_read;
    return reads == fail_read ? -1 : 0;
}
static u32 readl(char *address)
{
    assert(address == pmu + 0xd0 && reads % 3 == 2);
    ++reads;
    return reads == invalid_read ? U32_MAX : 0x40000000 ^ (reads == drift_read);
}
"""
tests = r"""
static void check(bool enabled, bool valid_route, u32 route, unsigned expected_reads,
                  const char *reason)
{
    struct s31_icg_bench b = { &aon, pmu };
    struct s31_prepared_bench p = { &b, enabled };
    struct s31_rc_trial rc = { &p };
    struct s31_rx_phy_snapshot sample = { .lp_route_valid = valid_route, .lp_route = route };

    guards = reads = 0;
    capture(&p, &rc, &sample, 7);
    assert(reads == expected_reads);
    assert(sample.lp_root_valid == (reason && !strcmp(reason, "ok")));
    assert(reason ? !strcmp(reason, sample.lp_root_reason) : !sample.lp_root_reason);
    if (sample.lp_root_valid) {
        assert(sample.lp_root.root == 0x04000000 && sample.lp_root.probe == 0x200);
        assert(sample.lp_root.power == 0x40000000);
    } else {
        assert(!sample.lp_root.root && !sample.lp_root.probe && !sample.lp_root.power);
    }
}
int main(void)
{
    check(false, true, 0, 0, 0);
    check(true, false, 0, 0, "route");
    check(true, true, 1, 0, "route");
    check(true, true, 0, 6, "ok");
    for (lose_guard = 1; lose_guard <= 3; lose_guard++)
        check(true, true, 0, (lose_guard - 1) * 3, "guard");
    lose_guard = 0;
    for (drift_read = 4; drift_read <= 6; drift_read++)
        check(true, true, 0, 6, "unstable");
    drift_read = 0;
    fail_read = 5;
    check(true, true, 0, 5, "read");
    fail_read = 0;
    invalid_read = 3;
    check(true, true, 0, 3, "read");
}
"""
with tempfile.TemporaryDirectory() as directory:
    cfile = Path(directory) / "test.c"
    binary = Path(directory) / "test"
    cfile.write_text(prefix + definitions + collector + """
static void capture(struct s31_prepared_bench *p, struct s31_rc_trial *rc,
                    struct s31_rx_phy_snapshot *sample, u32 fe)
{
    u32 route = 0;
""" + dispatch + "\n}\n" + tests)
    for flags in ([], ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]):
        subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", "-O2", *flags,
                        str(cfile), "-o", str(binary)], check=True)
        subprocess.run([binary], check=True)
print("D70B_ROOT_CAPTURE_MODEL_PASS optimized and sanitized")
