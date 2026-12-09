#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the extracted D67–D70 RX window and LPCON changes."""
from pathlib import Path
import subprocess
import sys
import tempfile

source = (Path(sys.argv[1]) / "drivers/soc/esp32s31-wifi-irq.c").read_text()


def section(first, last):
    return source[source.index(first):source.index(last, source.index(first))]


model = r"""
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int64_t ktime_t;
typedef long long s64;
typedef unsigned dma_addr_t;
#define __iomem
#define noinline
#define U32_MAX UINT32_MAX
#define ARRAY_SIZE(x) (sizeof(x) / sizeof((x)[0]))
#define BIT(x) (1u << (x))
#define GENMASK(h,l) ((UINT32_MAX >> (31-(h))) & (UINT32_MAX << (l)))
#define S31_LPCON_CLK_BASE BIT(2)
#define S31_LPCON_CLK_COEX BIT(1)
#define S31_LPCON_CLK_WIFIPWR BIT(0)
#define lockdep_assert_held(lock) ((void)0)
#define container_of(ptr, type, member) ((type *)((char *)(ptr) - offsetof(type, member)))
#define S31_RF_PWC 0x184
#define S31_RF_PWC_ON 0xffff0000u
#define S31_PMU_CLK_STATE0 0x1c8
#define S31_MODEM_CLK_CONF1 0x14
#define S31_ANA_CONF1 0x1c
#define S31_ANA_CONF2 0x20
#define S31_MAC_RX_FE_FORCED_OFF 0x4080ca50
#define S31_MAC_RX_FE_RELEASED 0x4080c850
#define S31_MAC_RELOAD_CTRL 0
#define S31_MAC_RELOAD_BASE 1
#define S31_MAC_RX_POLICY 2
#define S31_MAC_RELOAD_CLEARED 1
#define S31_RX_AGC_GATE 0
#define S31_RX_AGC_DISABLE BIT(29)
#define S31_MAC_ON_RX_WINDOW_MS 4000
#define S31_MAC_RX_WINDOW_US 200000
#define S31_PREP_LP 0
#define EIO 5
#define dma_wmb() ((void)0)
#define min(a,b) ((a)<(b)?(a):(b))
#define ktime_before(a,b) ((a)<(b))
#define ktime_add_ms(a,b) ((a)+(b)*1000000LL)
#define ktime_add_us(a,b) ((a)+(b)*1000LL)
#define ktime_us_delta(a,b) (((a)-(b))/1000)
#define ktime_sub(a,b) ((a)-(b))
static ktime_t now, hold_start;
enum {
    COEX_OK = 8, COEX_NO_SNAPSHOT, COEX_NO_SNIFFER, COEX_NO_RELEASE,
    COEX_BAD_PRE, COEX_PRE_DRIFT, COEX_SET_DROP, COEX_SET_READBACK,
    COEX_RESTORE_DROP, COEX_EXPIRED_BEFORE, COEX_EXPIRED_ACTIVE,
    COEX_OWNER_LOST, COEX_DISABLE_DROP, COEX_POST_INVALID,
    COEX_FOREIGN_BIT, COEX_POWER_LOST, COEX_LATE_REFUSAL, COEX_END,
    ROUTE_ZERO = COEX_END, ROUTE_PRE_GUARD, ROUTE_POST_GUARD, ROUTE_ALL_ONES, ROUTE_END
};
static unsigned phys_reads, writes, logs, fe_state, case_id;
static unsigned route_reads, route_logs;
static bool route_guard_lost;

static bool coex_case(void) { return case_id >= COEX_OK && case_id < COEX_END; }
static u32 lp_clock;
static unsigned coex_writes, fail_stop, verified, lpc_reads_after_set;
static bool owner_live, power_live;
static u32 hw_ctrl, policy, stores[16];
static unsigned addresses[51];
static unsigned char pmu[0x400], sys[0x34], lp[0x5c], ana[0x40];
static unsigned char agc[4], dma_data[4];
static bool snapshot_guard, first_dma_check_after_hold;
static const unsigned expected_addresses[] = {
    0x2070401c, 0x20704184, 0x207041c8, 0x207041cc, 0x207041d0, 0x207041d4, 0x20704208,
    0x20109c04, 0x20109c0c, 0x20109c14, 0x2010f018, 0x2010f020,
    0x2010f800, 0x2010f804, 0x2010f818, 0x2010f81c, 0x2010f820
};
static ktime_t ktime_get(void) { return ++now; }

static u32 readl(void *addr)
{
    uintptr_t a = (uintptr_t)addr;
    if (addr == lp + S31_LPCON_WIFI_LP_CLK_CONF) {
        assert(case_id >= ROUTE_ZERO && case_id < ROUTE_END);
        assert(owner_live && power_live);
        assert((hw_ctrl == 0x8005b000) == (phys_reads > 17));
        route_reads++;
        route_guard_lost = case_id == ROUTE_POST_GUARD;
        return case_id == ROUTE_ALL_ONES ? U32_MAX : 0;
    }
    if (addr == &hw_ctrl)
        return hw_ctrl;
    if (coex_case() && addr == lp + S31_LPCON_CLK_CONF) {
        assert(owner_live && power_live);
        if (case_id == COEX_SET_READBACK && coex_writes == 1 &&
            ++lpc_reads_after_set == 2)
            return 4;
        return lp_clock;
    }
    const struct { unsigned char *ptr; size_t len; unsigned address; } blocks[] = {
        {pmu, sizeof(pmu), 0x20704000}, {sys, sizeof(sys), 0x20109c00},
        {lp, sizeof(lp), 0x2010f000}, {ana, sizeof(ana), 0x2010f800},
    };

    for (size_t i = 0; i < ARRAY_SIZE(blocks); i++) {
        uintptr_t offset = a - (uintptr_t)blocks[i].ptr;
        if (offset >= blocks[i].len)
            continue;
        assert(phys_reads < ARRAY_SIZE(addresses));
        if (!coex_case())
            assert((hw_ctrl == 0x8005b000) == (writes >= 5 && writes < 6));
        unsigned phys = blocks[i].address + offset;
        addresses[phys_reads++] = phys;
        switch (phys) {
        case 0x2070401c: return case_id == 6 ? 0 : 0x5dc00000;
        case 0x20704184: return S31_RF_PWC_ON;
        case 0x207041cc:
        case 0x207041d0: return U32_MAX;
        case 0x20704208: return 0xc0000000;
        case 0x2010f018: return case_id == 3 ? 0 : 4;
        case 0x2010f800:
            return case_id == COEX_POST_INVALID && hold_start ? U32_MAX : BIT(25); /* BUSY is compatible with LOCK_UNKNOWN. */
        default: return 0;
        }
    }
    assert(false);
    return 0;
}

static void writel(u32 value, void *addr)
{
    if (addr == lp + S31_LPCON_CLK_CONF) {
        assert(owner_live && power_live && hw_ctrl == 0x0005b000);
        assert(value == (coex_writes ? 4u : 6u));
        coex_writes++;
        if (case_id == COEX_SET_DROP || (case_id == COEX_RESTORE_DROP && coex_writes == 2))
            return;
        lp_clock = value;
        if (case_id == COEX_FOREIGN_BIT)
            lp_clock |= BIT(0); /* Simulated external drift. */
        if (case_id == COEX_OWNER_LOST)
            owner_live = false;
        if (case_id == COEX_POWER_LOST)
            power_live = false;
        return;
    }
    if (coex_case() && addr == &hw_ctrl && value == 0x8005b000)
        assert(lp_clock == 6);
    if (case_id == COEX_DISABLE_DROP && addr == &hw_ctrl && value == 0x0005b000)
        return;
    assert(writes < ARRAY_SIZE(stores));
    stores[writes++] = value;
    *(u32 *)addr = value;
}

static void dev_info(void *dev, const char *fmt, ...)
{
    (void)dev;
    if (strstr(fmt, "S31_MAC_RX_COEX")) {
        char line[256];
        va_list args;
        va_start(args, fmt);
        vsnprintf(line, sizeof(line), fmt, args);
        va_end(args);
        fail_stop += strstr(line, "outcome=fail-stop") != NULL;
        verified += strstr(line, "outcome=verified") != NULL;
        if (case_id == COEX_LATE_REFUSAL && strstr(line, "edge=set"))
            now += 3900000000LL;
    }
    assert(!strstr(fmt, "S31_RX_LP_ROOT"));
    if (strstr(fmt, "S31_RX_LP_ROUTE")) {
        assert(case_id >= ROUTE_ZERO && hw_ctrl == 0x0005b000);
        route_logs++;
    }
    if (strstr(fmt, "S31_RX_PHY_SNAPSHOT")) {
        char line[512];
        va_list args;
        va_start(args, fmt);
        vsnprintf(line, sizeof(line), fmt, args);
        va_end(args);
        assert(hw_ctrl == 0x0005b000);
        if (!coex_case())
            assert(fe_state == S31_MAC_RX_FE_FORCED_OFF);
        assert(strstr(line, "lock=LOCK_UNKNOWN"));
        logs++;
    }
}

struct runtime {
    uint64_t deadline_ms;
    struct { struct { struct { unsigned long long generation; } live; } lease; } session;
};
struct s31_icg_bench { void *pmu, *ana, *fe, *rx_agc, *lp_aon, *hp, *timg0, *timg_tee, *timg_pms_self, *timg_pms_timer; };
static void udelay(unsigned usec) { (void)usec; assert(!"unexpected TIMG0 delay"); }
static int regmap_read(void *map, unsigned offset, u32 *word)
{
    /* D70-B is default-off in this legacy window model. */
    assert(!"unexpected LP AON read");
    return !map && offset && word;
}
struct s31_prepared_journal { u32 expected[1]; int (*check)(struct s31_prepared_journal *); };
struct s31_prepared_bench {
    u32 rx_dma_capacity;
    struct s31_icg_bench *b;
    struct runtime *runtime;
    void *sys, *lp, *dev;
    bool worker_mac_on_rx_phy_snapshot, worker_mac_on_rx_sniffer, worker_mac_on_rx_release;
    bool worker_mac_on_rx_coex, mac_rx_coex_on;
    bool worker_mac_on_rx_lp_route, worker_mac_on_rx_lp_root, worker_mac_on_rx_d71;
    struct s31_prepared_journal journal;
    bool worker_mac_on_rx_d72, mac_rx_wifipwr_on;
    bool worker_mac_on_rx_d73, mac_rx_d73_coex_on, d73_uncertain;
    bool worker_mac_on_rx_d74, worker_mac_on_rx_d75, worker_mac_on_rx_d78;
    u32 d72_check_gate;
    unsigned mac_clock_attempted;
    struct { unsigned commands; } rx_pbus;
};
struct s31_mac_on_rx {
    void *regs[3];
    u32 *expected, gate, agc;
    int reload_state;
    bool agc_tracked;
};
struct s31_mac_reload {
    int enable_attempted, enable_verified, enable_checkpoints, tx_checkpoints, tx_pairs;
    u32 tx_before[11];
};
struct s31_rc_trial {
    struct s31_d75_window *d75;
    struct s31_prepared_bench *p;
    struct s31_mac_on_rx *joint;
    struct s31_mac_reload *rx_window;
    const u32 *clocks;
    ktime_t deadline;
    u64 reserve;
};
""".replace("typedef int64_t ktime_t;", "typedef int64_t ktime_t;\ntypedef uint64_t u64;")

stubs = r"""
/* D75 is default-off in this legacy window model. D75 edge logic is
 * extracted and independently exercised by test-wifi-d71-route.py.
 * Every D75-only stub must trap if a legacy path enters it. */
static bool s31_d75_scope(const struct s31_rc_trial *rc)
{ (void)rc; assert(!"D78 disabled"); return false; }
static bool s31_d75_bb_read(const struct s31_rc_trial *rc, struct s31_d75_pair *pair)
{ (void)rc; (void)pair; assert(!"D75 disabled"); return false; }
static bool s31_d75_time(const struct s31_rc_trial *rc, unsigned ms)
{ (void)rc; (void)ms; assert(!"D75 disabled"); return false; }
static bool s31_d75_access(const struct s31_rc_trial *rc)
{ (void)rc; assert(!"D75 disabled"); return false; }
static bool s31_d75_bb_live(const struct s31_rc_trial *rc)
{ (void)rc; assert(!"D75 disabled"); return false; }
static bool s31_d75_guard(struct s31_rc_trial *rc)
{ (void)rc; assert(!"D75 disabled"); return false; }
static void s31_d75_read_pair(void *reg, struct s31_d75_pair *pair)
{ (void)reg; (void)pair; assert(!"D75 disabled"); }
static bool s31_d75_pair_is(const struct s31_d75_pair *pair, u32 word)
{ (void)pair; (void)word; assert(!"D75 disabled"); return false; }
static bool s31_d75_transition(struct s31_rc_trial *rc, bool set)
{ (void)rc; (void)set; assert(!"D75 disabled"); return false; }
static bool s31_d75_disable(struct s31_rc_trial *rc, u32 *ctrl)
{ (void)rc; (void)ctrl; assert(!"D75 disabled"); return false; }
static void s31_d75_report(const struct s31_rc_trial *rc, const struct s31_mac_rx_window *window,
                           const char *stage, const char *failure, int ret, ktime_t fe_inverse)
{ (void)rc; (void)window; (void)stage; (void)failure; (void)ret; (void)fe_inverse; assert(!"D75 disabled"); }
static u64 s31_runtime_now_ms(void *p)
{
    assert(p);
    return now / 1000000;
}
static int s31_runtime_clock_check(struct s31_prepared_journal *j)
{
    (void)j;
    assert(!"unexpected D71 guard");
    return false;
}
static int s31_prepared_check_policy(struct s31_prepared_journal *j, u32 gate)
{
    (void)j; (void)gate;
    assert(!"unexpected D72 policy guard");
    return 0;
}
static int s31_runtime_clock_grant(struct s31_prepared_bench *p)
{
    (void)p;
    assert(!"unexpected D72 grant");
    return 0;
}
static bool s31_worker_bias_time_check(struct s31_prepared_bench *p, u64 reserve, bool report)
{
    (void)p; (void)reserve; (void)report;
    return snapshot_guard && !(case_id == ROUTE_POST_GUARD && route_guard_lost);
}
static bool s31_worker_rc_check(struct s31_rc_trial *rc) { return rc->joint != NULL; }
static bool s31_worker_mac_rx_window_inventory(const struct s31_rc_trial *rc)
{
    return rc->rx_window != NULL;
}
static bool s31_worker_mac_rx_window_active(struct s31_rc_trial *rc, u32 fe)
{
    assert(fe == fe_state);
    if (coex_case())
        return owner_live && power_live && now < rc->deadline &&
               lp_clock == (rc->p->mac_rx_coex_on ? 6u : 4u) &&
               rc->joint->expected[S31_MAC_RELOAD_CTRL] == hw_ctrl;
    assert(rc->joint->expected[S31_MAC_RELOAD_CTRL] == hw_ctrl);
    if (case_id == ROUTE_PRE_GUARD && phys_reads == 17 && !route_guard_lost) {
        /* One-shot failure affects the diagnostic only. */
        route_guard_lost = true;
        return false;
    }
    return !(case_id == 5 && hw_ctrl & BIT(31) && hold_start);
}
static bool s31_worker_mac_on_rx_live(const struct s31_rc_trial *rc)
{
    return owner_live && now < rc->deadline && rc->joint;
}
static bool s31_worker_rf_pwr_match(struct s31_prepared_bench *p, const u32 *clocks, u32 power)
{
    assert(p && power == S31_RF_PWC_ON);
    (void)clocks;
    return power_live;
}
static bool s31_worker_mac_reload_pair(const struct s31_rc_trial *rc, void *reg, u32 addr,
                                      u32 *word, bool log, const char *stage)
{
    assert(owner_live && power_live && !addr && !log && !stage);
    bool valid = s31_worker_mac_on_rx_live(rc) && (*word = readl(reg)) == readl(reg) &&
                 s31_worker_mac_on_rx_live(rc);
    if (case_id == COEX_PRE_DRIFT)
        lp_clock = 6;
    return valid;
}
static bool s31_worker_mac_reload_desc(const u8 *cpu, dma_addr_t dma, struct s31_rc_trial *rc,
                                       bool check_live)
{
    (void)dma; (void)rc; (void)check_live;
    if (hold_start)
        first_dma_check_after_hold = true;
    return *cpu == 0;
}
static bool s31_worker_mac_rx_window_observe(struct s31_rc_trial *rc, const char *phase)
{
    return rc && phase;
}
static void s31_worker_mac_rx_window_sample(struct s31_mac_rx_window_sample *s, const u8 *cpu)
{
    s->desc[0] = *cpu;
}
static bool s31_worker_mac_rx_window_geometry(const struct s31_mac_rx_window *w, u32 capacity)
{
    assert(capacity == 2216);
    return w->after[0].desc[0] == w->after[1].desc[0];
}
static unsigned s31_worker_mac_rx_window_report(struct s31_rc_trial *rc,
                                               const struct s31_mac_rx_window *w,
                                               unsigned *changed)
{
    assert(rc && w->after[0].desc[0] == dma_data[0]);
    *changed = w->after[0].desc[0] != w->before.desc[0];
    return 0;
}
static unsigned tail_reports;

static void s31_worker_mac_rx_window_report_tail(struct s31_rc_trial *rc,
                                                 const struct s31_mac_rx_window *w)
{
    assert(rc && w->after[0].desc[0] == dma_data[0]);
    assert(hw_ctrl == 0x0005b000 && policy == 0x0001e7c0 && !rc->p->mac_rx_coex_on);
    tail_reports++;
}
static int s31_worker_mac_rx_sniffer(struct s31_rc_trial *rc, u32 *expected,
                                   const u8 *cpu, dma_addr_t dma, u32 baseline, bool install)
{
    const u32 vals[] = { baseline, 0x3e7c0, 0x3e6c0, 0x3e440 };
    assert(rc && cpu && dma && !(hw_ctrl & BIT(31)));
    for (unsigned i = 0; i < 3; i++)
        writel(vals[install ? i+1 : 2-i], &policy);
    expected[S31_MAC_RX_POLICY] = policy;
    if (install && case_id == COEX_EXPIRED_BEFORE)
        now += 3900000000LL;
    return 0;
}
static int s31_worker_mac_rx_release(struct s31_rc_trial *rc, bool release)
{
    assert(rc && !(hw_ctrl & BIT(31)));
    writel(release ? S31_MAC_RX_FE_RELEASED : S31_MAC_RX_FE_FORCED_OFF, &fe_state);
    return 0;
}
static int s31_worker_rx_pbus_enter(struct s31_rc_trial *rc) { return !rc; }
static int s31_worker_rx_pbus_exit(struct s31_rc_trial *rc) { return !rc; }
static int s31_worker_rx_clock(struct s31_rc_trial *rc, bool on) { return !rc && on; }
static const u32 s31_rx_pbus_on[] = {1}, s31_rx_pbus_off[] = {0};
static int s31_worker_rx_pbus_sequence(struct s31_rc_trial *rc, const u32 *words, size_t count)
{
    assert(words && count == 1);
    rc->p->rx_pbus.commands += count;
    return 0;
}
static int s31_worker_rx_agc_store(struct s31_rc_trial *rc, void *reg, u32 old, u32 new)
{
    return !rc && !reg && old != new;
}
static int s31_worker_rx_agc_pulse(struct s31_rc_trial *rc, u32 saved, unsigned *pulses)
{
    assert(rc && saved);
    *pulses = 2;
    return 0;
}
static void usleep_range(unsigned low, unsigned high)
{
    assert(low == 200000 && high == 201000 && hw_ctrl == 0x8005b000);
    hold_start = now;
    now += low * 1000LL;
    dma_data[0] = case_id == 2;
    snapshot_guard = case_id != 4;
    if (case_id == COEX_EXPIRED_ACTIVE)
        now += 4000000000LL;
}
"""

main = r"""
int main(void)
{
    u32 baseline[16];
    unsigned baseline_count = 0;
    for (case_id = 0; case_id < ROUTE_END; case_id++) {
        u32 expected[] = {0x0005b000, 42, 0x0001e7c0};
        struct s31_mac_rx_window w = {};
        struct runtime r = {.session.lease.live.generation = 1};
        struct s31_icg_bench b = {.pmu = pmu, .ana = case_id == 7 ? NULL : ana, .rx_agc = agc};
        struct s31_prepared_bench p = {
            .rx_dma_capacity = 2216,
            .b = &b, .runtime = &r, .sys = sys, .lp = lp,
            .worker_mac_on_rx_phy_snapshot = case_id != 0 && case_id != COEX_NO_SNAPSHOT,
            .worker_mac_on_rx_sniffer = case_id != COEX_NO_SNIFFER,
            .worker_mac_on_rx_release = case_id != COEX_NO_RELEASE,
            .worker_mac_on_rx_coex = coex_case(),
            .worker_mac_on_rx_lp_route = case_id >= ROUTE_ZERO,
        };
        struct s31_mac_on_rx j = {
            .regs = {&hw_ctrl}, .expected = expected, .gate = 0xc3c4bef5,
            .agc = 0x32404ffe, .reload_state = 1, .agc_tracked = true,
        };
        struct s31_mac_reload reload = {
            .enable_attempted = 2, .enable_verified = 2, .enable_checkpoints = 3,
            .tx_checkpoints = 3, .tx_pairs = 33,
        };
        struct s31_rc_trial rc = {.p = &p, .joint = &j, .deadline = 5000000000};
        hw_ctrl = expected[0];
        policy = expected[2];
        fe_state = S31_MAC_RX_FE_FORCED_OFF;
        now = 100;
        lp_clock = case_id == COEX_BAD_PRE ? 0 : 4;
        owner_live = power_live = true;
        coex_writes = fail_stop = verified = lpc_reads_after_set = 0;
        hold_start = phys_reads = writes = logs = route_reads = route_logs = 0;
        route_guard_lost = false;
        dma_data[0] = 0;
        snapshot_guard = true;
        first_dma_check_after_hold = false;

        tail_reports = 0;
        int ret = s31_worker_mac_rx_window_trial(&rc, &reload, &w, expected, dma_data, 1, 42);
        assert(tail_reports == (ret == 0));
        assert(!first_dma_check_after_hold);
        if (case_id < ROUTE_ZERO)
            assert(!route_reads && !route_logs);
        if (case_id >= ROUTE_ZERO) {
            assert(!ret && !coex_writes && logs == 3 && route_logs == 3);
            assert(sizeof(w.phy[0].words) == 17 * sizeof(u32));
            assert(writes == baseline_count && !memcmp(baseline, stores, writes * sizeof(*stores)));
            assert(route_reads == (case_id == ROUTE_PRE_GUARD ? 2 :
                                   case_id == ROUTE_POST_GUARD ? 1 : 3));
            for (unsigned i = 0; i < 3; i++) {
                const struct s31_rx_phy_snapshot *s = &w.phy[i];
                bool valid = case_id == ROUTE_ZERO || (case_id == ROUTE_PRE_GUARD && i);
                assert(s->lp_route_valid == valid);
                assert(s->lp_route == (case_id == ROUTE_ALL_ONES ? U32_MAX : 0));
                if (case_id != ROUTE_POST_GUARD || i == 0)
                    assert(!strcmp(s->lp_route_reason, valid ? "ok" :
                                   case_id == ROUTE_ALL_ONES ? "invalid-word" : "guard"));
            }
            continue;
        }
        if (coex_case()) {
            assert(!rc.rx_window && rc.deadline == 5000000000);
            assert(ret == (case_id == COEX_OK ? 0 : -EIO));
            assert(verified == (case_id == COEX_OK));
            assert(fail_stop == (case_id == COEX_RESTORE_DROP ||
                                 case_id == COEX_EXPIRED_ACTIVE ||
                                 case_id == COEX_OWNER_LOST ||
                                 case_id == COEX_DISABLE_DROP ||
                                 case_id == COEX_FOREIGN_BIT ||
                                 case_id == COEX_POWER_LOST));
            unsigned count = case_id == COEX_OK || case_id == COEX_SET_READBACK ||
                             case_id == COEX_RESTORE_DROP || case_id == COEX_POST_INVALID ||
                             case_id == COEX_LATE_REFUSAL ? 2 :
                             case_id == COEX_SET_DROP || fail_stop ? 1 : 0;
            assert(coex_writes == count);
            unsigned endpoint = case_id == COEX_BAD_PRE ? 0 :
                                case_id == COEX_PRE_DRIFT ? 6 :
                                case_id == COEX_FOREIGN_BIT ? 7 : fail_stop ? 6 : 4;
            assert(lp_clock == endpoint);
            if (case_id == COEX_OK || case_id == COEX_POST_INVALID) {
                assert(hw_ctrl == 0x0005b000 && policy == 0x0001e7c0 && !p.mac_rx_coex_on);
                assert(w.phy[0].words[10] == 4 && w.phy[1].words[10] == 6 &&
                       w.phy[2].words[10] == 6);
            }
            if (case_id == COEX_DISABLE_DROP || case_id == COEX_EXPIRED_ACTIVE)
                assert(hw_ctrl == 0x8005b000 && !logs);
            continue;
        }
        assert(!coex_writes && !verified && !fail_stop);
        if (case_id == 5) {
            assert(ret == -EIO && phys_reads == 34 && !logs);
            assert(writes == 5 && hw_ctrl & BIT(31));
            continue;
        }
        assert(!ret && !rc.rx_window && rc.deadline == 5000000000);
        assert(hw_ctrl == 0x0005b000 && policy == 0x0001e7c0);
        if (!case_id) {
            assert(!phys_reads && !logs);
            baseline_count = writes;
            memcpy(baseline, stores, writes * sizeof(*stores));
            continue;
        }
        assert(writes == baseline_count && !memcmp(baseline, stores, writes * sizeof(*stores)));
        assert(logs == 3 && w.phy[0].timestamp < w.phy[1].timestamp);
        assert(w.phy[2].timestamp - w.phy[1].timestamp >= 200000000);
        unsigned count = case_id == 3 || case_id == 7 ? 12 : case_id == 6 ? 7 : 17;
        const char *reason = case_id == 3 ? "ana-gate" :
                             case_id == 6 ? "power" : case_id == 7 ? "unmapped" : "ok";
        for (unsigned i = 0; i < 3; i++) {
            const struct s31_rx_phy_snapshot *s = &w.phy[i];
            if (case_id == 4 && i == 2) {
                assert(!s->valid && !strcmp(s->reason, "guard"));
                break;
            }
            assert(s->valid == (1u << count) - 1 && !strcmp(s->reason, reason));
            assert(!memcmp(addresses + i * count, expected_addresses, count * sizeof(unsigned)));
        }
        assert(phys_reads == (case_id == 4 ? 2 : 3) * count);
    }
    puts("D68_D69_EXTRACTED_WINDOW_PASS");
    puts("D70_EXTRACTED_ROUTE_PASS");
}
"""

with tempfile.TemporaryDirectory(prefix="s31-d68-") as tmp:
    path = Path(tmp)
    (path / "test.c").write_text(
        section("#define S31_LPCON_WIFI_LP_CLK_CONF", "#define S31_LPCON_CLK_BASE")
        + model + section("#define S31_D75_BB_OFFSET", "struct s31_rc_trial {")
        + section("#define S31_D71_INVERSE_RESERVE_MS", "struct s31_mac_rx_window_sample")
        + "struct s31_mac_rx_window_sample { u8 desc[4]; };\n"
        + section("enum s31_rx_phy_phase {", "static bool s31_worker_mac_rx_window_inventory")
        + stubs + section("static void s31_rx_phy_read(", "static bool s31_d75_time(")
        + section("static void s31_d71_report_edge(", "/*\n * D66 changes")
        + section("static noinline int s31_worker_mac_rx_window_trial(", "static int s31_worker_mac_clock_trial(")
        + main
    )
    for flags in (["-O2"], ["-O2", "-g", "-fsanitize=address,undefined",
                              "-fno-sanitize-recover=all", "-fno-omit-frame-pointer", "-no-pie"]):
        subprocess.run(["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", *flags,
                        str(path / "test.c"), "-o", str(path / "test")], check=True)
        subprocess.run([str(path / "test")], check=True)
