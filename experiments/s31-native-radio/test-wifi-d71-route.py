#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile the exact D71–D75 guards and transitions against fault-injected MMIO."""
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
#include <stddef.h>
#define U32_MAX UINT32_MAX
#define lockdep_assert_held(lock) assert(bench_locked)
#define container_of(ptr, type, member) ((type *)((char *)(ptr) - offsetof(type, member)))
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;
typedef int64_t ktime_t;
typedef int64_t s64;
typedef uint64_t u64;
#define __iomem
#define S31_RX_PHY_LPCON_CLK 10
struct runtime {
    u64 deadline_ms;
    struct { struct { struct { u64 generation; } live; } lease; } session;
};
#define BIT(n) (1u << (n))
#define GENMASK(h, l) ((UINT32_MAX >> (31 - (h))) & (UINT32_MAX << (l)))
#define ARRAY_SIZE(x) (sizeof(x) / sizeof((x)[0]))
#define min(a, b) ((a) < (b) ? (a) : (b))
#define noinline
#define S31_RX_PHY_WORDS 17
#define S31_PREP_LP 0
#define S31_MAC_RELOAD_CTRL 0
#define S31_MODEM_CLK_CONF1 0x14
#define S31_RF_PWC_ON 0xffff0000
struct s31_icg_bench { void *lp_aon, *pmu, *fe; };
struct s31_prepared_journal { u32 expected[1]; int (*check)(struct s31_prepared_journal *); };
struct s31_prepared_bench {
    struct s31_icg_bench *b;
    struct s31_prepared_journal journal;
    bool worker_mac_on_rx_d71, worker_mac_on_rx_d72, mac_rx_wifipwr_on;
    bool worker_mac_on_rx_coex, mac_rx_coex_on;
    bool worker_mac_on_rx_d73, mac_rx_d73_coex_on, d73_uncertain;
    bool worker_mac_on_rx_d74, worker_mac_on_rx_d75, worker_mac_on_rx_d78;
    struct runtime *runtime;
    u32 d72_check_gate;
    void *lp, *sys;
};
struct joint { u32 expected[1]; void *regs[1]; };
struct s31_d75_window;
struct s31_d75_pair;
struct s31_mac_reload { int unused; };
struct s31_rc_trial {
    struct s31_d75_window *d75;
    const struct s31_d75_pair *d75_candidate;
    struct s31_mac_reload *rx_window;
    struct s31_prepared_bench *p;
    struct joint *joint;
    const u32 *clocks;
    ktime_t deadline;
    unsigned reserve;
};
static u32 lp[32], pmu[64], fe[576], aon[2], control;
static u32 stat_word, sys_regs[8], reset0, reset1;
#define clk1 sys_regs[5]
#define bb_word sys_regs[6]
static const u32 s31_mac_clock_words[] = {0, 0, 0x001be7ff};
static unsigned bb_reads, bb_writes, mac_writes, bad_bb_read, lose_owner_after_store;
static u32 bad_bb_word;
static struct s31_mac_reload reload;
static bool tx_safe;
static unsigned stall_after_store_ms;
static unsigned stall_after_store;
static unsigned stat_reads, brx_reads;
static u32 brx_word;
static ktime_t mpdu_return_at;
static bool lose_brx_guard, expire_on_mpdu;
static bool lose_post_guard, stall_read, prepared_lease;
static struct runtime runtime;
static struct s31_icg_bench bench = { aon, pmu, fe };
static struct s31_prepared_bench prepared = {
    .b = &bench, .runtime = &runtime, .journal.expected = {0x66660000}, .lp = lp, .sys = sys_regs,
};
static struct joint joint = {{0x0005b000}, {&control}};
static struct s31_rc_trial rc = { .p = &prepared, .joint = &joint, .reserve = 40 };
static ktime_t now, outer;
static unsigned guards, reads, writes, fail_guard, fail_prepared, fail_power, fail_aon;
static unsigned drift_read, drop_write;
static bool owner, bench_locked;
static unsigned gate_policy_checks, fail_gate_policy, nested_checks, gate_writes;

static ktime_t ktime_get(void) { return ++now; }
static ktime_t ktime_add_ms(ktime_t t, unsigned ms) { return t + ms; }
static ktime_t ktime_sub(ktime_t a, ktime_t b) { return a - b; }
static u64 s31_runtime_now_ms(struct s31_prepared_bench *p)
{
    assert(p == &prepared);
    return now;
}
static bool ktime_before(ktime_t a, ktime_t b) { return a < b; }
static int s31_prepared_check_hw(struct s31_prepared_journal *j);
static int s31_runtime_clock_check(struct s31_prepared_journal *j);
static bool s31_worker_mac_on_rx_access(const struct s31_rc_trial *trial)
{
    assert(trial->p == &prepared && bench_locked);
    return owner && prepared_lease && !reset0 && !reset1 &&
           now < trial->deadline && now + trial->reserve < outer;
}
static bool s31_worker_mac_on_rx_live(const struct s31_rc_trial *trial);
static int s31_runtime_clock_grant(struct s31_prepared_bench *p)
{
    assert(p == &prepared && bench_locked);
    return owner;
}
static int s31_prepared_check_policy(struct s31_prepared_journal *j, u32 gate)
{
    assert(j == &prepared.journal && bench_locked && owner);
    if (gate != U32_MAX && ++gate_policy_checks == fail_gate_policy)
        return 0;
    return lp[8] == 0x66660000 && (gate == U32_MAX || lp[6] == gate);
}
static bool s31_rx_lp_route_guard(struct s31_rc_trial *trial, u32 expected_fe)
{
    assert(trial->p == &prepared && expected_fe == 0x4080c850);
    ++guards;
    if (prepared.journal.check != s31_runtime_clock_check) {
        ++nested_checks;
        if (!prepared.journal.check(&prepared.journal))
            return false;
    }
    return s31_worker_mac_on_rx_live(trial) && guards != fail_guard &&
           (!trial->d75 || (tx_safe && control == joint.expected[0] &&
                            fe[0x890 / 4] == expected_fe));
}
static int s31_runtime_clock_check(struct s31_prepared_journal *j)
{
    assert(j == &prepared.journal);
    return (!fail_prepared || guards != fail_prepared) && s31_prepared_check_hw(j);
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
    if (reg == &bb_word)
        return ++bb_reads == bad_bb_read ? bad_bb_word : bb_word;
    if (reg == &clk1)
        return clk1;
    if (reg == &stat_word) {
        ++stat_reads;
        if (lose_post_guard)
            owner = false;
        if (stall_read)
            now += 250;
        if (mpdu_return_at)
            now = mpdu_return_at;
        if (expire_on_mpdu)
            outer = now;
        return stat_word;
    }
    if (reg == &brx_word) {
        assert(stat_reads == 1 && !brx_reads++);
        if (lose_brx_guard)
            owner = false;
        return brx_word;
    }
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
    assert(owner && bench_locked);
    if (reg == &bb_word) {
        assert((value == 2 || value == 0) && bb_word == (value ^ 2));
        assert(lp[6] == 7 && lp[3] == 1 && control == 0x0005b000 && tx_safe);
        ++bb_writes;
    } else if (reg == &control) {
        assert((value == 0x8005b000 || value == 0x0005b000) && bb_word == 2);
        ++mac_writes;
    } else if (reg == lp + 6) {
        assert(bb_word == 0);
        assert(((value == 4 || value == 5) && lp[6] == (value ^ 1)) ||
               (prepared.worker_mac_on_rx_d73 && (value == 5 || value == 7) &&
                lp[6] == (value ^ 2)));
        assert(lp[3] == 1 && control == 0x0005b000 && fe[0x890 / 4] == 0x4080c850);
        assert(prepared.journal.check == s31_runtime_clock_check);
        ++gate_writes;
    } else {
        assert(reg == lp + 3 && value <= 1 && lp[6] == 4);
        assert(lp[3] == (value ^ 1));
    }
    if (++writes != drop_write)
        *(u32 *)reg = value;
    if (writes == lose_owner_after_store)
        owner = false;
    if (writes == stall_after_store)
        now += stall_after_store_ms;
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
        .d71 = {.valid = true, .words = {{.gate = 4, .force = 4}}},
        .timg = {.valid = true, .changed = true},
    };
    lp[3] = 0;
    lp[6] = lp[7] = 4;
    lp[8] = 0x66660000;
    aon[0] = 0x04000000;
    aon[1] = 0;
    pmu[0xd0 / 4] = 0x40000000;
    fe[0x890 / 4] = 0x4080c850;
    control = joint.expected[0] = 0x0005b000;
    rc.deadline = outer = 4000;
    now = guards = reads = writes = 0;
    stat_reads = brx_reads = reset0 = reset1 = 0;
    mpdu_return_at = 0;
    lose_brx_guard = expire_on_mpdu = prepared.worker_mac_on_rx_d78 = false;
    clk1 = 0x001be7ff;
    runtime.deadline_ms = 4000;
    runtime.session.lease.live.generation = 1;
    prepared_lease = tx_safe = true;
    rc.d75 = NULL;
    rc.rx_window = NULL;
    prepared.worker_mac_on_rx_d75 = false;
    bb_word = bb_reads = bb_writes = mac_writes = bad_bb_read = lose_owner_after_store = 0;
    stall_after_store_ms = stall_after_store = 0;
    prepared.worker_mac_on_rx_d74 = lose_post_guard = stall_read = false;
    fail_guard = fail_prepared = fail_power = fail_aon = drop_write = drift_read = 0;
    owner = bench_locked = true;
    gate_policy_checks = fail_gate_policy = nested_checks = gate_writes = 0;
    prepared.worker_mac_on_rx_d71 = true;
    prepared.worker_mac_on_rx_d72 = prepared.mac_rx_wifipwr_on = false;
    prepared.worker_mac_on_rx_coex = prepared.mac_rx_coex_on = false;
    prepared.worker_mac_on_rx_d73 = prepared.mac_rx_d73_coex_on = prepared.d73_uncertain = false;
    prepared.journal.check = s31_runtime_clock_check;
}

static int transition(bool enable, bool recovery)
{
    return s31_d71_transition(&rc, &pre, enable ? &set : &restore, enable, recovery);
}

static struct s31_d71_edge gate_set, gate_restore;

static void start_d72(void)
{
    reset();
    gate_set = gate_restore = (struct s31_d71_edge){};
    prepared.worker_mac_on_rx_d72 = true;
    assert(!transition(true, false));
    assert(lp[3] == 1 && lp[6] == 4 && gate_writes == 0);
    guards = reads = gate_policy_checks = nested_checks = 0;
}

static int enable_gate(void)
{
    int ret = s31_d72_transition(&rc, &set.after.words[0], &gate_set, true);
    assert(prepared.journal.check == s31_runtime_clock_check);
    return ret;
}

static int inverse_gate(bool started, bool disabled)
{
    int ret = s31_d72_inverse(&rc, &set, &gate_set, &gate_restore, started, disabled);
    assert(prepared.journal.check == s31_runtime_clock_check);
    return ret;
}

static void test_prepared_gate_profiles(void)
{
    reset();
    assert(s31_runtime_clock_check(&prepared.journal));
    lp[6] = 5;
    assert(!s31_runtime_clock_check(&prepared.journal));
    lp[6] = 6;
    assert(!s31_runtime_clock_check(&prepared.journal));

    prepared.worker_mac_on_rx_d71 = false;
    prepared.worker_mac_on_rx_coex = prepared.mac_rx_coex_on = true;
    assert(s31_runtime_clock_check(&prepared.journal));
    lp[6] = 7;
    assert(!s31_runtime_clock_check(&prepared.journal));
    lp[6] = 4;
    assert(!s31_runtime_clock_check(&prepared.journal));

    prepared.mac_rx_wifipwr_on = true;
    lp[6] = 5;
    assert(!s31_runtime_clock_check(&prepared.journal));
    prepared.worker_mac_on_rx_d72 = true;
    assert(!s31_runtime_clock_check(&prepared.journal));
}

static void test_d72(void)
{
    start_d72();
    assert(!enable_gate() && gate_set.verified && nested_checks == 6);
    assert(lp[6] == 5 && prepared.mac_rx_wifipwr_on && gate_writes == 1);
    assert(s31_runtime_clock_check(&prepared.journal));
    lp[6] = 4;
    assert(!s31_runtime_clock_check(&prepared.journal));
    lp[6] = 5;
    assert(inverse_gate(true, false) == -EIO && !gate_restore.begin);
    assert(!inverse_gate(true, true) && gate_restore.verified && gate_restore.store);
    assert(inverse_gate(true, true) == -EIO && gate_writes == 2);
    assert(!transition(false, false) && lp[3] == 0 && lp[6] == 4);

    start_d72();
    drop_write = 2;
    assert(enable_gate() == -EIO && gate_set.store && !gate_set.verified && lp[6] == 4);
    assert(!inverse_gate(false, false) && gate_restore.verified && !gate_restore.store);
    assert(!transition(false, false) && gate_writes == 1);

    start_d72();
    fail_guard = 4;
    assert(enable_gate() == -EIO && !prepared.mac_rx_wifipwr_on && lp[6] == 5);
    assert(!s31_runtime_clock_check(&prepared.journal));
    assert(!inverse_gate(false, false) && gate_restore.store);
    assert(!transition(false, false) && gate_writes == 2);

    for (unsigned i = 1; i <= 18; i++) {
        start_d72();
        fail_gate_policy = i;
        assert(enable_gate() == -EIO);
        assert(gate_writes == (i > 9));
        if (gate_set.store)
            assert(!inverse_gate(false, false));
        else
            assert(inverse_gate(false, false) == -EIO && !gate_restore.begin);
    }

    for (unsigned i = 0; i < 13; i++) {
        start_d72();
        assert(!enable_gate());
        switch (i) {
        case 0: lp[6] = 7; break;
        case 1: lp[3] = 0; break;
        case 2: lp[7] = 8; break;
        case 3: lp[8] ^= 0x10; break;
        case 4: control |= BIT(31); break;
        case 5: fe[0x890 / 4] ^= 1; break;
        case 6: aon[0] ^= 1; break;
        case 7: aon[1] = 1; break;
        case 8: pmu[0xd0 / 4] ^= 1; break;
        case 9: owner = false; break;
        case 10: outer = now; break;
        case 11: fail_power = guards + 1; break;
        case 12: drift_read = reads + 4; break;
        }
        assert(inverse_gate(true, true) == -EIO && !gate_restore.verified && gate_writes == 1);
        assert(inverse_gate(true, true) == -EIO && gate_writes == 1);
        assert(transition(false, false) == -EIO && writes == 2);
    }

    start_d72();
    assert(!enable_gate());
    drop_write = 3;
    assert(inverse_gate(true, true) == -EIO && gate_restore.store && lp[6] == 5);
    assert(inverse_gate(true, true) == -EIO && gate_writes == 2);
    assert(transition(false, false) == -EIO && writes == 3);

    start_d72();
    rc.deadline = 1600;
    assert(enable_gate() == -EIO && !gate_writes);
    puts("D72_WIFIPWR_GATE_FAULT_MODEL_PASS");
}

static struct s31_d71_edge coex_set, coex_restore;

static void start_d73(void)
{
    start_d72();
    prepared.worker_mac_on_rx_d73 = true;
    coex_set = coex_restore = (struct s31_d71_edge){};
    assert(!enable_gate() && lp[6] == 5);
}

static int enable_coex(void)
{
    int ret = s31_d73_transition(&rc, &gate_set.after.words[0], &coex_set, true, false, false);
    assert(prepared.journal.check == s31_runtime_clock_check);
    return ret;
}

static int inverse_coex(bool started, bool disabled)
{
    int ret = s31_d73_inverse(&rc, &gate_set, &coex_set, &coex_restore, started, disabled);
    assert(prepared.journal.check == s31_runtime_clock_check);
    return ret;
}

static void test_d73(void)
{
    start_d73();
    assert(!enable_coex() && coex_set.store && coex_set.verified && gate_writes == 2);
    assert(lp[6] == 7 && s31_runtime_clock_check(&prepared.journal));
    assert(inverse_coex(true, false) == -EIO && !coex_restore.begin);
    assert(!inverse_coex(true, true) && coex_restore.store && coex_restore.verified);
    assert(inverse_coex(true, true) == -EIO && gate_writes == 3);
    assert(lp[6] == 5 && s31_runtime_clock_check(&prepared.journal));
    assert(!inverse_gate(true, true) && !transition(false, false) && writes == 6);

    start_d73();
    drop_write = writes + 1;
    assert(enable_coex() == -EIO && coex_set.store && !coex_set.verified && lp[6] == 5);
    assert(!inverse_coex(false, false) && coex_restore.verified && !coex_restore.store);
    assert(!inverse_gate(false, false) && !transition(false, false) && writes == 5);

    start_d73();
    fail_guard = guards + 5;
    assert(enable_coex() == -EIO && coex_set.store && lp[6] == 7);
    assert(!inverse_coex(false, false) && coex_restore.store && lp[6] == 5);
    assert(!inverse_gate(false, false) && !transition(false, false));

    start_d73();
    rc.deadline = 2201;
    assert(enable_coex() == -EIO && !coex_set.store);
    lp[6] = 7; /* A foreign endpoint is not owned by an unattempted SET. */
    assert(inverse_coex(false, false) == -EIO && !coex_restore.store);
    lp[6] = 5;
    assert(inverse_coex(false, false) == -EIO && inverse_gate(false, false) == -EIO);
    assert(transition(false, false) == -EIO && writes == 2);

    for (unsigned i = 0; i < 10; i++) {
        start_d73();
        assert(!enable_coex());
        switch (i) {
        case 0: drop_write = writes + 1; break;
        case 1: lp[6] = 5; break;
        case 2: lp[3] = 0; break;
        case 3: lp[7] = 8; break;
        case 4: control |= BIT(31); break;
        case 5: fe[0x890 / 4] ^= 1; break;
        case 6: outer = now; break;
        case 7: rc.deadline = now; break;
        case 8: owner = false; break;
        case 9: fail_gate_policy = gate_policy_checks + 2; break;
        }
        assert(inverse_coex(true, true) == -EIO && coex_restore.begin);
        assert(!coex_restore.verified && !!coex_restore.store == (i == 0));
        assert(inverse_coex(true, true) == -EIO && gate_writes == 2u + (i == 0));
        assert(inverse_gate(true, true) == -EIO && !gate_restore.store);
        assert(transition(false, false) == -EIO);
    }

    start_d73();
    fail_guard = guards + 4; /* Lose the guard after pairing, before the store. */
    assert(enable_coex() == -EIO && !coex_set.store);
    assert(!inverse_coex(false, false) && !coex_restore.store && lp[6] == 5);
    assert(!inverse_gate(false, false) && !transition(false, false));
    puts("D73_COEX_ON_WIFIPWR_FAULT_MODEL_PASS");
}

static void test_d74(void)
{
    for (unsigned i = 0; i < 36; i++) {
        bool early_ok = !i || i >= 32;
        struct s31_rx_phy_snapshot active = {
            .valid = GENMASK(16, 0), .reason = "ok", .lp_root_valid = true,
            .words = {[S31_RX_PHY_LPCON_CLK] = 7},
            .lp_route_valid = true, .lp_route = 1,
            .d71 = {.valid = true, .words = {{.route = 1, .force = 4, .gate = 7}}},
            .timg = {.valid = true},
        };
        struct s31_d74_observer observer = {.reg = &stat_word, .generation = 1};

        start_d73();
        assert(!enable_coex());
        unsigned baseline_writes = writes;
        prepared.worker_mac_on_rx_d74 = true;
        control = joint.expected[0] = 0x8005b000;
        stat_word = 0x12340006;
        switch (i) {
        case 0: break;
        case 1: prepared.worker_mac_on_rx_d74 = false; break;
        case 2: observer.reg = NULL; observer.map_reason = "claim"; break;
        case 3: observer.reg = NULL; observer.map_reason = "map"; break;
        case 4: runtime.session.lease.live.generation++; break;
        case 5: prepared_lease = false; break;
        case 6: prepared.mac_rx_wifipwr_on = false; break;
        case 7: prepared.mac_rx_d73_coex_on = false; break;
        case 8: prepared.d73_uncertain = true; break;
        case 9: clk1 = 0x0038e7ff; break;
        case 10: reset0 = 1; break;
        case 11: reset1 = 1; break;
        case 12: fail_power = guards + 1; break;
        case 13: lp[3] = 0; break;
        case 14: lp[6] = 5; break;
        case 15: lp[7] = 8; break;
        case 16: lp[8] ^= 1; break;
        case 17: aon[0] ^= 1; break;
        case 18: aon[1] = 1; break;
        case 19: pmu[0xd0 / 4] ^= 1; break;
        case 20: fe[0x890 / 4] ^= 1; break;
        case 21: control ^= BIT(31); break;
        case 22: pre.timg.changed = false; break;
        case 23: active.valid ^= 1; break;
        case 24: active.lp_route_valid = false; break;
        case 25: active.reason = "guard"; break;
        case 26: rc.deadline = now + 2202; break;
        case 27: outer = now + rc.reserve + 2202; break;
        case 28: owner = false; break;
        case 29: stat_word = UINT32_MAX; break;
        case 30: lose_post_guard = true; break;
        case 31: stall_read = true; break;
        }
        s31_d74_observe(&rc, &observer, &pre, &active, true);
        assert(!observer.samples[1].attempted && !stat_reads);
        s31_d74_observe(&rc, &observer, &pre, &active, false);
        assert(observer.samples[0].attempted == (i != 1));
        assert(observer.samples[0].read == (early_ok || i >= 29));
        assert(observer.samples[0].valid == early_ok);
        if (i == 2 || i == 3)
            assert(observer.samples[0].reason == observer.map_reason);

        unsigned before_retry = stat_reads;
        s31_d74_observe(&rc, &observer, &pre, &active, false);
        assert(stat_reads == before_retry);
        stat_word = 33;
        switch (i) {
        case 32: runtime.session.lease.live.generation++; break;
        case 33: active.d71.valid = false; break;
        case 34: rc.deadline = now + 1126; break;
        case 35: outer = now + rc.reserve + 1126; break;
        }
        s31_d74_observe(&rc, &observer, &pre, &active, true);
        s31_d74_observe(&rc, &observer, &pre, &active, true);
        assert(observer.samples[1].attempted == early_ok);
        assert(observer.samples[1].valid == !i && stat_reads == before_retry + !i);
        assert(writes == baseline_writes);
        if (!i) {
            assert(observer.samples[0].word == 0x12340006 && observer.samples[1].word == 33);
            assert(observer.samples[0].pre_guard && observer.samples[0].post_guard);
        }
        if (!i || i == 29) {
            control = joint.expected[0] = 0x0005b000;
            assert(!inverse_coex(true, true) && !inverse_gate(true, true));
            assert(!transition(false, false) && writes == baseline_writes + 3);
        }
    }
    puts("D74_MPDU_OBSERVER_FAULT_MODEL_PASS");
}

static struct s31_d75_window d75;
static struct s31_d71_edge coex_set, coex_restore;

static void start_d75(void)
{
    start_d72();
    assert(!s31_d72_transition(&rc, &set.after.words[0], &gate_set, true));
    prepared.worker_mac_on_rx_d73 = prepared.worker_mac_on_rx_d74 = true;
    coex_set = coex_restore = (struct s31_d71_edge){};
    assert(!s31_d73_transition(&rc, &gate_set.after.words[0], &coex_set, true, false, false));
    assert(lp[6] == 7 && writes == 3 && !bb_writes);
    prepared.worker_mac_on_rx_d75 = true;
    d75 = (struct s31_d75_window){.reload = &reload, .generation = 1};
    rc.d75 = &d75;
    rc.rx_window = &reload;
}

static void d75_enable(void)
{
    d75.enable_store = ktime_get();
    writel(0x8005b000, &control);
    joint.expected[0] = 0x8005b000;
    s31_d75_read_pair(&control, &d75.enabled);
}

static void test_d75_timing(void)
{
    struct s31_d74_observer observer = {.reg = &stat_word, .generation = 1};
    unsigned extra;

    start_d75();
    extra = 2 * S31_D72_GATE_EDGE_RESERVE_MS + s31_d73_reserve(&rc);
    rc.deadline = now + 2933; /* D74 physical admission, rounded down to ms. */
    assert(!s31_d71_window_time(&rc, extra + S31_D72_POST_RX_RESERVE_MS));
    assert(s31_d71_window_time(&rc, extra + s31_d73_post_rx_ms(&rc)));
    rc.deadline = now + 2676;
    assert(!s31_d71_window_time(&rc, extra + s31_d73_post_rx_ms(&rc)));
    rc.deadline = now + 2678;
    assert(s31_d71_window_time(&rc, extra + s31_d73_post_rx_ms(&rc)));

    start_d75();
    assert(s31_d75_transition(&rc, true));
    d75_enable();
    s31_d74_observe(&rc, &observer, &pre, NULL, false);
    assert(!observer.samples[0].attempted && !stat_reads);
    s31_d74_observe(&rc, &observer, &pre, NULL, true);
    assert(observer.samples[1].valid && stat_reads == 1);
    assert(s31_d75_pair_is(&d75.mpdu_before, 2) && s31_d75_pair_is(&d75.mpdu_after, 2));

    start_d75();
    assert(s31_d75_transition(&rc, true));
    d75_enable();
    observer.samples[1] = (struct s31_d74_sample){};
    rc.deadline = now + S31_D74_INVERSE_MS + S31_D75_INVERSE_MS + 50;
    s31_d74_observe(&rc, &observer, &pre, NULL, true);
    assert(observer.samples[1].attempted && !stat_reads &&
           !strcmp(observer.samples[1].reason, "reserve"));
    assert(s31_d75_disable(&rc, &joint.expected[0]));
    assert(s31_d75_transition(&rc, false));
}

static void test_d78(void)
{
    enum {
        OK, LEGACY, STALE, INACTIVE, OWNER, CLOCK, RESET, TX, BB,
        POST_OWNER, CUTOFF, SHORT_LOCAL, SHORT_LEASE, BETWEEN_LEASE, END,
    };

    for (unsigned scenario = OK; scenario < END; ++scenario) {
        struct s31_d74_observer observer = {
            .reg = &stat_word, .generation = 1, .brx.reg = &brx_word,
        };
        bool mpdu = scenario == OK || scenario == POST_OWNER || scenario == CUTOFF ||
                    scenario == BETWEEN_LEASE;
        bool brx = scenario == OK || scenario == POST_OWNER;

        start_d75();
        assert(s31_d75_transition(&rc, true));
        d75_enable();
        prepared.worker_mac_on_rx_d78 = true;
        stat_word = 0x12340006;
        brx_word = 0x10008;
        unsigned before_writes = writes + bb_writes + mac_writes;

        s31_d74_observe(&rc, &observer, &pre, NULL, false);
        assert(!observer.samples[0].attempted);
        switch (scenario) {
        case LEGACY: rc.d75 = NULL; break;
        case STALE: runtime.session.lease.live.generation++; break;
        case INACTIVE: d75.active = false; break;
        case OWNER: owner = false; break;
        case CLOCK: clk1 ^= 1; break;
        case RESET: reset0 = 1; break;
        case TX: tx_safe = false; break;
        case BB: bb_word = 0; break;
        case POST_OWNER: lose_brx_guard = true; break;
        /* The mock increments time at ktime_get(), including MPDU end. */
        case CUTOFF: mpdu_return_at = now + S31_D74_SAMPLE_MS - 1; break;
        case BETWEEN_LEASE: expire_on_mpdu = true; break;
        case SHORT_LOCAL:
            rc.deadline = now + 1 + S31_D74_SAMPLE_MS + S31_D74_INVERSE_MS + S31_D75_INVERSE_MS;
            break;
        case SHORT_LEASE:
            outer = now + 1 + rc.reserve + S31_D74_SAMPLE_MS +
                    S31_D74_INVERSE_MS + S31_D75_INVERSE_MS;
            break;
        }
        s31_d74_observe(&rc, &observer, &pre, NULL, true);
        s31_d74_observe(&rc, &observer, &pre, NULL, true);
        assert(stat_reads == mpdu && brx_reads == brx);
        assert(observer.samples[1].valid == (scenario == OK));
        if (scenario == BETWEEN_LEASE) {
            assert(!strcmp(observer.samples[1].reason, "between-loads"));
            assert(observer.samples[1].end < observer.samples[1].cutoff);
        }
        assert(writes + bb_writes + mac_writes == before_writes);
        if (scenario == OK) {
            assert(d75.mpdu_before.at <= observer.brx.mpdu_begin &&
                   observer.brx.mpdu_begin <= observer.brx.mpdu_end &&
                   observer.brx.mpdu_end <= observer.brx.brx_begin &&
                   observer.brx.brx_begin <= observer.brx.brx_end &&
                   observer.brx.brx_end <= d75.mpdu_after.at &&
                   observer.samples[1].end < observer.samples[1].cutoff);
        }
    }
    puts("D78_SLOT_GUARD_MODEL_PASS");
}

static void test_d75(void)
{
    start_d75();
    assert(s31_d75_transition(&rc, true) && bb_word == 2 && bb_writes == 1);
    assert(s31_worker_mac_on_rx_live(&rc));
    d75_enable();
    assert(s31_d75_disable(&rc, &joint.expected[0]) && mac_writes == 2);
    assert(s31_d75_transition(&rc, false) && bb_word == 0 && bb_writes == 2);
    assert(d75.set.end < d75.enable_store && d75.enable_store < d75.disable.store &&
           d75.disable.end < d75.restore.store);
    assert(!s31_d73_inverse(&rc, &gate_set, &coex_set, &coex_restore, true, true));
    assert(d75.restore.end < coex_restore.store);
    assert(!s31_d72_inverse(&rc, &set, &gate_set, &gate_restore, true, true));
    assert(!transition(false, false) && lp[6] == 4 && lp[3] == 0 && writes == 10);

    for (unsigned fault = 0; fault < 10; fault++) {
        start_d75();
        switch (fault) {
        case 0: prepared.worker_mac_on_rx_d74 = false; break;
        case 1: prepared.worker_mac_on_rx_coex = true; break;
        case 2: runtime.session.lease.live.generation++; break;
        case 3: bb_word = 0x10003800; break;
        case 4: bb_word = UINT32_MAX; break;
        case 5: bad_bb_read = bb_reads + 2; bad_bb_word = 2; break;
        case 6: lp[6] = 5; break;
        case 7: control = 0x8005b000; break;
        case 8: outer = now + S31_D74_INVERSE_MS; break;
        case 9: rc.deadline = now + S31_D74_INVERSE_MS; break;
        }
        assert(!s31_d75_transition(&rc, true) && !bb_writes);
        assert(!s31_d75_transition(&rc, false) && !bb_writes);
    }

    start_d75();
    drop_write = writes + 1;
    assert(!s31_d75_transition(&rc, true) && bb_writes == 1 && !bb_word);
    assert(s31_d75_transition(&rc, false) && !d75.restore.store && bb_writes == 1);

    start_d75();
    assert(s31_d75_transition(&rc, true));
    assert(s31_d75_transition(&rc, false) && !bb_word && !mac_writes);

    start_d75();
    lose_owner_after_store = writes + 1;
    assert(!s31_d75_transition(&rc, true) && bb_word == 2);
    assert(!s31_d75_transition(&rc, false) && bb_writes == 1 && lp[6] == 7);

    start_d75();
    assert(s31_d75_transition(&rc, true));
    drop_write = writes + 1;
    d75_enable();
    assert(s31_d75_disable(&rc, &joint.expected[0]) && !d75.disable.store);
    assert(s31_d75_transition(&rc, false) && bb_writes == 2);

    for (unsigned fault = 0; fault < 10; fault++) {
        start_d75();
        assert(s31_d75_transition(&rc, true));
        d75_enable();
        switch (fault) {
        case 0: drop_write = writes + 1; break;
        case 1: control = 0x8005b001; break;
        case 2: owner = false; break;
        case 3: clk1 |= BIT(21); break;
        case 4: fe[0x890 / 4] ^= 1; break;
        case 5: tx_safe = false; break;
        case 6: outer = now; break;
        case 7: prepared_lease = false; break;
        case 8: bad_bb_read = bb_reads + 2; bad_bb_word = UINT32_MAX; break;
        case 9: lose_owner_after_store = writes + 1; break;
        }
        assert(!s31_d75_disable(&rc, &joint.expected[0]));
        assert(!s31_d75_transition(&rc, false) && bb_word == 2 && lp[6] == 7);
    }

    start_d75();
    assert(s31_d75_transition(&rc, true));
    d75_enable();
    assert(s31_d75_disable(&rc, &joint.expected[0]));
    drop_write = writes + 1;
    assert(!s31_d75_transition(&rc, false) && bb_word == 2 && lp[6] == 7);
    assert(!s31_d75_transition(&rc, false) && bb_writes == 2);
    start_d75();
    stall_after_store = writes + 1;
    stall_after_store_ms = S31_D75_SET_MS;
    assert(!s31_d75_transition(&rc, true) && bb_word == 2 && !d75.set.verified);
    assert(s31_d75_transition(&rc, false) && !bb_word);

    start_d75();
    assert(s31_d75_transition(&rc, true));
    d75_enable();
    stall_after_store = writes + 1;
    stall_after_store_ms = S31_D75_INVERSE_MS;
    assert(!s31_d75_disable(&rc, &joint.expected[0]) && control == 0x0005b000);
    assert(!s31_d75_transition(&rc, false) && bb_word == 2 && lp[6] == 7);

    start_d75();
    assert(s31_d75_transition(&rc, true));
    d75_enable();
    assert(s31_d75_disable(&rc, &joint.expected[0]));
    bb_word |= BIT(12);
    assert(!s31_d75_transition(&rc, false) && bb_word == 0x1002 && bb_writes == 1);
    test_d75_timing();
    test_d78();
    puts("D75_BB_EDGE_MODEL_PASS");
}

int main(void)
{
    test_d75();
    test_d74();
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
    test_prepared_gate_profiles();
    test_d72();
    test_d73();
}
"""

code = (
    prefix
    + section("#define S31_LPCON_WIFI_LP_CLK_CONF", "/* Keep the underlying PREPARED")
    + section("#define S31_D75_BB_OFFSET", "struct s31_rc_trial {")
    + section("static bool s31_worker_rx_word_matches(", "static int s31_worker_rx_clock(")
    + section("static bool s31_d75_scope(", "static bool s31_worker_mac_on_rx_guard(const struct s31_rc_trial *rc)\n{")
    + section("#define S31_MAC_RX_WINDOW_US", "struct s31_mac_rx_window_sample")
    + section("static int s31_prepared_check_hw(", "/* The write journal remains")
    + section("#define S31_LP_AON_ROOT_CLK_CONF", "struct s31_mac_rx_window {")
    + section("static bool s31_d71_live(", "static void s31_rx_lp_route_capture(")
    + section("static bool s31_d71_sample(", "static void s31_d74_report(")
    + section("static bool s31_d71_can_inverse(", "static void s31_d75_report_edge(")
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
