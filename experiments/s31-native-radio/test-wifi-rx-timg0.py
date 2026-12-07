#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the exact passive TIMG0 collector with a read-only MMIO model."""
from pathlib import Path
import subprocess
import sys
import tempfile

source = (Path(sys.argv[1]) / "drivers/soc/esp32s31-wifi-irq.c").read_text()
definitions = source[source.index("#define S31_LP_AON_ROOT_CLK_CONF"):
                     source.index("struct s31_mac_rx_window {")]
collector = source[source.index("static const char *s31_rx_timg_guard("):
                   source.index("/* Call only at an existing successful window guard")]
prefix = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8;
typedef uint32_t u32;
typedef int64_t ktime_t;
typedef int64_t s64;
typedef uint64_t u64;
#define __iomem
#define noinline
#define BIT(n) (1U << (n))
#define GENMASK(h, l) ((BIT((h) + 1) - 1) & ~(BIT(l) - 1))
#define ARRAY_SIZE(x) (sizeof(x) / sizeof((x)[0]))
#define S31_RX_PHY_WORDS 17
#define S31_LPCON_CLK_CONF 0x18
#define S31_LPCON_WIFI_LP_CLK_CONF 0x0c
#define S31_LPCON_CLK_BASE 4
struct s31_icg_bench {
    void *timg0, *timg_tee, *timg_pms_self, *timg_pms_timer, *pmu, *hp, *lp_aon;
};
struct s31_prepared_bench { struct s31_icg_bench *b; void *lp; };
struct s31_rc_trial { struct s31_prepared_bench *p; ktime_t deadline; };

static u32 timer[64], tee, self, permission, pmu[64], hp[128], aon[2], lp[8];
static unsigned guards, lose_guard, timg_reads, reads, result_reads, timeout_reads;
static unsigned drift_config_at, drift_clock_at, timeout_at, expire_at, rdy_at;
static u32 results[5];
static ktime_t now;
static u32 expected_route;

static ktime_t ktime_get(void) { return ++now; }
static void udelay(unsigned usec) { assert(usec == 8); }
static bool ktime_before(ktime_t a, ktime_t b) { return a < b; }
static bool s31_rx_lp_route_guard(struct s31_rc_trial *rc, u32 fe)
{
    assert(fe == 7);
    return ++guards != lose_guard && now < rc->deadline;
}
static int regmap_read(void *map, unsigned offset, u32 *word)
{
    ++reads;
    assert(map == hp || map == aon);
    *word = ((u32 *)map)[offset / 4];
    if (map == hp && offset == 0x118 && guards == drift_clock_at)
        *word ^= 2;
    return 0;
}
static u32 readl(void *address)
{
    ++reads;
    for (unsigned i = 0; i < ARRAY_SIZE(timer); i++) {
        if (address != &timer[i])
            continue;
        ++timg_reads;
        if (i == 0x6c / 4) {
            assert(result_reads < ARRAY_SIZE(results));
            if (result_reads + 1 == expire_at)
                now = 100;
            return results[result_reads++];
        }
        if (i == 0x80 / 4)
            return timer[i] | (++timeout_reads == timeout_at);
        if (i == 0x24 / 4 && guards == drift_config_at)
            return timer[i] ^ 1;
        if (i == 0x68 / 4 && guards == rdy_at)
            return timer[i] ^ BIT(15);
        break;
    }
    return *(u32 *)address;
}
/* No MMIO write stub. Linking a write into the extracted collector must fail. */
"""
tests = r"""
static void reset(void)
{
    tee = 3;
    self = permission = 0x11;
    hp[0x114 / 4] = 0x921;
    hp[0x118 / 4] = 0x11;
    aon[0] = 0x04000000;
    aon[1] = 0;
    pmu[0xd0 / 4] = 0x40000000;
    lp[0x18 / 4] = 4;
    lp[0x0c / 4] = 0;
    timer[0xf8 / 4] = 0x02209142;
    timer[0xfc / 4] = 0x70000000;
    timer[0] = timer[0x24 / 4] = 0x60002000;
    timer[0x68 / 4] = 0x11000;
    timer[0x80 / 4] = 0xffffff98;
    for (unsigned i = 0; i < ARRAY_SIZE(results); i++)
        results[i] = 0x8281;
    lose_guard = drift_config_at = drift_clock_at = timeout_at = expire_at = rdy_at = 0;
}

static void check(bool on, bool root, const char *reason, unsigned samples, bool changed)
{
    struct s31_icg_bench b = { on ? timer : NULL, &tee, &self, &permission, pmu, hp, aon };
    struct s31_prepared_bench p = { &b, lp };
    struct s31_rc_trial rc = { &p, 100 };
    struct s31_rx_phy_snapshot s = {
        .lp_root_valid = root,
        .lp_root = { 0x04000000, 0, 0x40000000 },
    };
    u32 before[ARRAY_SIZE(timer)];

    memcpy(before, timer, sizeof(timer));
    guards = reads = timg_reads = result_reads = timeout_reads = 0;
    now = 0;
    s31_rx_timg_capture(&rc, &s, 7, expected_route, S31_LPCON_CLK_BASE);
    assert(reason ? s.timg.reason && !strcmp(s.timg.reason, reason) : !s.timg.reason);
    assert(s.timg.valid == (reason && !strcmp(reason, "ok")));
    assert(s.timg.changed == changed);
    assert(s.timg.samples == samples && result_reads == samples);
    if (s.timg.valid)
        assert(s.timg.begin > 0 && s.timg.end > s.timg.begin);
    assert(!memcmp(s.timg.raw, results, samples * sizeof(u32)));
    assert(!memcmp(timer, before, sizeof(timer)));
}
int main(void)
{
    reset();
    check(false, true, NULL, 0, false);
    assert(!reads && !guards);
    check(true, false, "root", 0, false);
    assert(!reads && !guards);
    for (lose_guard = 1; lose_guard <= 4; lose_guard++) {
        check(true, true, "guard", lose_guard > 2 ? 5 : 0, false);
        assert(timg_reads == (lose_guard - 1) * 8 + (lose_guard > 2 ? 2 : 0));
    }
    reset();
    check(true, true, "ok", 5, false);
    results[4] = 0x8201;
    check(true, true, "ok", 5, true);
    lp[0x0c / 4] = 1;
    check(true, true, "lp-config", 0, false);
    expected_route = 1;
    check(true, true, "ok", 5, true);
    lp[0x0c / 4] = expected_route = 0;
    for (unsigned i = 0; i < 6; i++) {
        static const u32 invalid[] = {0x8200, 1, 0x8203, (181 << 7) | 1,
                                     (501 << 7) | 1, UINT32_MAX};
        results[1] = invalid[i];
        check(true, true, "invalid-sample", 5, false);
    }
    reset();
    rdy_at = 3;
    check(true, true, "ok", 5, false);
    assert(guards == 4 && timg_reads == 26 && timeout_reads == 7);
    rdy_at = 1;
    check(true, true, "ok", 5, false);
    timer[0x68 / 4] |= BIT(15);
    check(true, true, "ok", 5, false);
    rdy_at = 0;
    for (unsigned bit = 0; bit < 32; bit++) {
        if (bit == 15)
            continue;
        timer[0x68 / 4] ^= BIT(bit);
        check(true, true, "timg-config", 0, false);
        timer[0x68 / 4] ^= BIT(bit);
    }
    reset();
    timeout_at = 1;
    check(true, true, "timeout", 0, false);
    timeout_at = 4;
    check(true, true, "timeout", 5, false);
    timeout_at = 0;
    expire_at = 2;
    check(true, true, "guard", 2, false);
    reset();
    drift_config_at = 3;
    check(true, true, "timg-config", 5, false);
    reset();
    u32 *words[] = { &tee, &self, &permission, &hp[0x114 / 4], &hp[0x118 / 4],
                     &lp[0x18 / 4], &lp[0x0c / 4], &aon[0], &aon[1], &pmu[0xd0 / 4] };
    for (unsigned i = 0; i < ARRAY_SIZE(words); i++) {
        *words[i] ^= 1;
        check(true, true, i < 3 ? "permission" : i < 5 ? "clock" : "lp-config", 0, false);
        assert(!timg_reads);
        *words[i] ^= 1;
    }
    drift_clock_at = 3;
    check(true, true, "clock", 5, false);
    assert(timg_reads == 18);
}
"""
with tempfile.TemporaryDirectory() as directory:
    cfile = Path(directory) / "test.c"
    binary = Path(directory) / "test"
    cfile.write_text(prefix + definitions + collector + tests)
    for flags in ([], ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]):
        subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", "-O2", *flags,
                        str(cfile), "-o", str(binary)], check=True)
        subprocess.run([binary], check=True)
print("D70B2_TIMG0_MODEL_PASS optimized and sanitized")
