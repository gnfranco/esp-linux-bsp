#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile the exact D71 guard and transition code against fault-injected MMIO."""
from pathlib import Path
import subprocess
import sys
import tempfile

source = (Path(sys.argv[1]) / "drivers/soc/esp32s31-wifi-irq.c").read_text()


def section(first, last):
    begin = source.index(first)
    return source[begin:source.index(last, begin)]


prefix = r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;
typedef int64_t ktime_t;
#define BIT(n) (1u << (n))
#define GENMASK(h, l) ((UINT32_MAX >> (31 - (h))) & (UINT32_MAX << (l)))
#define ARRAY_SIZE(x) (sizeof(x) / sizeof((x)[0]))
#define noinline
#define S31_RX_PHY_WORDS 17
#define S31_PREP_LP 0
#define S31_MAC_RELOAD_CTRL 0
#define S31_RF_PWC_ON 0xffff0000
struct s31_icg_bench { void *lp_aon, *pmu, *fe; };
struct journal { u32 expected[1]; };
struct s31_prepared_bench {
    struct s31_icg_bench *b;
    struct journal journal;
    void *lp;
};
struct joint { u32 expected[1]; void *regs[1]; };
struct s31_rc_trial {
    struct s31_prepared_bench *p;
    struct joint *joint;
    const u32 *clocks;
    ktime_t deadline;
    unsigned reserve;
};
static u32 lp[32], pmu[64], fe[576], aon[2], control;
static struct s31_icg_bench bench = { aon, pmu, fe };
static struct s31_prepared_bench prepared = { &bench, {{0x66660000}}, lp };
static struct joint joint = {{0x0005b000}, {&control}};
static struct s31_rc_trial rc = { &prepared, &joint, NULL, 4000, 40 };
static ktime_t now, outer;
static unsigned guards, reads, writes, fail_guard, fail_prepared, fail_power, fail_aon;
static unsigned drift_read, drop_write;
static bool owner;

static ktime_t ktime_get(void) { return ++now; }
static ktime_t ktime_add_ms(ktime_t t, unsigned ms) { return t + ms; }
static bool ktime_before(ktime_t a, ktime_t b) { return a < b; }
static bool s31_rx_lp_route_guard(struct s31_rc_trial *trial, u32 expected_fe)
{
    assert(trial == &rc && expected_fe == 0x4080c850);
    ++guards;
    return owner && now < trial->deadline && guards != fail_guard;
}
static bool s31_runtime_clock_check(struct journal *j)
{
    assert(j == &prepared.journal);
    return guards != fail_prepared;
}
static bool s31_worker_rf_pwr_match(struct s31_prepared_bench *p, const u32 *clocks, u32 power)
{
    assert(p == &prepared && !clocks && power == S31_RF_PWC_ON);
    return guards != fail_power;
}
static bool s31_worker_bias_time_check(struct s31_prepared_bench *p, unsigned margin, bool log)
{
    assert(p == &prepared && !log);
    return now + margin < outer;
}
static u32 readl(void *reg)
{
    assert(owner);
    return *(u32 *)reg ^ (++reads == drift_read);
}
static int regmap_read(void *map, unsigned offset, u32 *out)
{
    assert(owner && map == aon && (offset == 0 || offset == 4));
    *out = readl(map + offset);
    return reads == fail_aon ? -EIO : 0;
}
static void writel(u32 value, void *reg)
{
    assert(owner && reg == lp + 3 && value <= 1);
    assert(*(u32 *)reg == (value ^ 1));
    if (++writes != drop_write)
        *(u32 *)reg = value;
}
"""

tests = r"""
static struct s31_rx_phy_snapshot pre;
static struct s31_d71_edge set, restore;
static void reset(void)
{
    set = restore = (struct s31_d71_edge){};
    pre = (struct s31_rx_phy_snapshot){
        .lp_route_valid = true,
        .d71 = {.valid = true, .words = {{.force = 4}}},
        .timg = {.valid = true, .changed = true},
    };
    lp[3] = 0;
    lp[6] = lp[7] = 4;
    lp[8] = 0x66660000;
    aon[0] = 0x04000000;
    aon[1] = 0;
    pmu[0xd0 / 4] = 0x40000000;
    fe[0x890 / 4] = 0x4080c850;
    control = 0x0005b000;
    rc.deadline = outer = 4000;
    now = guards = reads = writes = 0;
    fail_guard = fail_prepared = fail_power = fail_aon = drop_write = drift_read = 0;
    owner = true;
}

static int transition(bool enable, bool recovery)
{
    return s31_d71_transition(&rc, &pre, enable ? &set : &restore, enable, recovery);
}

int main(void)
{
    reset();
    assert(!transition(true, false) && set.verified && lp[3] == 1 && writes == 1);
    assert(!s31_d71_can_inverse(&set, &restore, true, false));
    assert(s31_d71_can_inverse(&set, &restore, true, true));
    assert(!transition(false, false) && restore.verified && lp[3] == 0 && writes == 2);
    assert(!s31_d71_can_inverse(&set, &restore, true, true));

    for (unsigned i = 0; i < 4; i++) {
        reset();
        switch (i) {
        case 0: pre.timg.changed = false; break;
        case 1: pre.timg.valid = false; break;
        case 2: pre.lp_route_valid = false; break;
        case 3: pre.d71.valid = false; break;
        }
        assert(transition(true, false) == -EIO && !reads && !writes);
        assert(!s31_d71_can_inverse(&set, &restore, false, false));
    }
    for (unsigned i = 1; i <= 3; i++) {
        for (unsigned guard = 0; guard < 3; guard++) {
            reset();
            if (guard == 0) fail_guard = i;
            if (guard == 1) fail_prepared = i;
            if (guard == 2) fail_power = i;
            assert(transition(true, false) == -EIO && !writes);
        }
    }
    for (unsigned i = 1; i <= 18; i++) {
        reset();
        drift_read = i;
        assert(transition(true, false) == -EIO && !writes);
    }
    reset();
    fail_aon = 7;
    assert(transition(true, false) == -EIO && !writes);
    reset();
    lp[7] = 8; /* Both force bits clear, full baseline differs. */
    assert(transition(true, false) == -EIO && !writes);
    reset();
    rc.deadline = 700;
    assert(transition(true, false) == -EIO && !writes);
    reset();
    outer = 740;
    assert(transition(true, false) == -EIO && !writes);

    reset();
    drop_write = 1;
    assert(transition(true, false) == -EIO && set.store && !set.verified);
    assert(s31_d71_can_inverse(&set, &restore, false, false));
    assert(transition(false, true) == -EIO && restore.verified && !restore.store && writes == 1);
    assert(!s31_d71_can_inverse(&set, &restore, false, false));

    reset();
    fail_guard = 4;
    assert(transition(true, false) == -EIO && set.store && !set.verified && lp[3] == 1);
    assert(!transition(false, true) && restore.verified && lp[3] == 0 && writes == 2);

    for (unsigned i = 0; i < 9; i++) {
        reset();
        assert(!transition(true, false));
        switch (i) {
        case 0: lp[3] = 3; break;
        case 1: lp[6] = 6; break;
        case 2: lp[7] = 5; break;
        case 3: lp[8] ^= 0x10; break;
        case 4: control |= BIT(31); break;
        case 5: fe[0x890 / 4] ^= 1; break;
        case 6: aon[0] ^= 1; break;
        case 7: owner = false; break;
        case 8: outer = now; break;
        }
        assert(transition(false, false) == -EIO && !restore.verified && writes == 1);
        assert(!s31_d71_can_inverse(&set, &restore, true, true));
    }
    reset();
    assert(!transition(true, false));
    drop_write = 2;
    assert(transition(false, false) == -EIO && lp[3] == 1 && writes == 2);
    assert(!s31_d71_can_inverse(&set, &restore, true, true));

    puts("D71_ROUTE_GUARD_MODEL_PASS");
}
"""

code = (
    prefix
    + section("#define S31_LPCON_WIFI_LP_CLK_CONF", "/* Keep the underlying PREPARED")
    + section("#define S31_MAC_RX_WINDOW_US", "struct s31_mac_rx_window_sample")
    + section("#define S31_LP_AON_ROOT_CLK_CONF", "struct s31_mac_rx_window {")
    + section("static bool s31_d71_live(", "static void s31_rx_lp_route_capture(")
    + section("static bool s31_d71_sample(", "static void s31_d71_report_edge(")
    + tests
)
with tempfile.TemporaryDirectory(prefix="s31-d71-") as directory:
    path = Path(directory)
    source_file = path / "test.c"
    binary = path / "test"
    source_file.write_text(code)
    for flags in ([], ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]):
        subprocess.run(["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-O2",
                        *flags, str(source_file), "-o", str(binary)], check=True)
        subprocess.run([binary], check=True)
