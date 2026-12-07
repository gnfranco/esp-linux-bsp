#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the extracted SAR2/XTAL inverse pair with ordered MMIO mocks."""
from pathlib import Path
import subprocess
import sys
import tempfile

source = (Path(sys.argv[1]) / "drivers/soc/esp32s31-wifi-irq.c").read_text()
opt_in = next(line for line in source.splitlines()
              if line.startswith("#define S31_RUNTIME_D70B2_XTAL_DIAG_DT "))
helpers = source[source.index("static noinline void s31_worker_xtal_inverse_refused("):
                 source.index("static int s31_worker_rc_master_command(")]
prefix = r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef unsigned int u32;
typedef unsigned long long u64;
typedef long long s64;
typedef s64 ktime_t;
#define noinline __attribute__((noinline))
#define S31_ANA_OBS_CFG 0
#define S31_ANA_OBS_ROUTE 1
#define S31_ANA_CONF1 0
#define S31_RC_GATE_SELECT (1U << 8)
#define S31_RC_TSENS_SELECT (1U << 11)

struct s31_icg_bench { char *ana; void *timg0; };
struct device { void *of_node; };
struct runtime {
    u64 deadline_ms;
    struct { struct { struct { u64 generation; } live; } lease; } session;
};
struct s31_prepared_bench {
    struct s31_icg_bench *b;
    struct device *dev;
    struct runtime *runtime;
};
struct s31_rc_trial {
    struct s31_prepared_bench *p;
    u32 expected[2];
    ktime_t deadline;
    u64 reserve;
};

static char calls[20], message[512];
static unsigned guards, reads, length, refuse, mismatch;
static u32 hardware;
static ktime_t now;
static bool opt_in;

static void record(char event)
{
    assert(length + 1 < sizeof(calls));
    calls[length++] = event;
    calls[length] = 0;
}
static bool s31_worker_rc_check(const struct s31_rc_trial *rc)
{
    record('G');
    assert(hardware == rc->expected[S31_ANA_OBS_CFG]);
    return ++guards != refuse;
}
static u32 readl(void *addr)
{
    assert(addr == &hardware);
    record('R');
    return ++reads == mismatch ? hardware ^ 1 : hardware;
}
static void writel(u32 value, void *addr)
{
    assert(addr == &hardware);
    record('W');
    hardware = value;
}
static bool of_property_present(void *node, const char *name)
{
    assert(node == &opt_in);
    assert(!strcmp(name, S31_RUNTIME_D70B2_XTAL_DIAG_DT));
    record('P');
    return opt_in;
}
static ktime_t ktime_get(void) { record('T'); return now; }
static s64 ktime_us_delta(ktime_t a, ktime_t b) { return (a - b) / 1000; }
static s64 ktime_to_ms(ktime_t t) { return t / 1000000; }
#define dev_info(dev, ...) do { \
    assert(dev); \
    record('L'); \
    snprintf(message, sizeof(message), __VA_ARGS__); \
} while (0)
"""
tests = r"""
static void check(unsigned fail_guard, unsigned bad_read, u32 start, bool enable,
                  bool timg, bool plain, const char *events, u32 end,
                  const char *diagnosis)
{
    struct device dev = { &opt_in };
    struct runtime runtime = { .deadline_ms = 115, .session.lease.live.generation = 1 };
    struct s31_icg_bench bench = { (char *)&hardware, timg ? &hardware : NULL };
    struct s31_prepared_bench p = { &bench, &dev, &runtime };
    struct s31_rc_trial rc = { &p, { start, 0x2004 }, 99000000, 20 };
    int result;

    refuse = fail_guard;
    mismatch = bad_read;
    guards = reads = length = 0;
    calls[0] = message[0] = 0;
    opt_in = enable;
    now = 100000000;
    hardware = start;

    if (plain)
        result = s31_worker_rc_conf(&rc, S31_ANA_OBS_CFG, S31_ANA_CONF1,
                                    S31_RC_GATE_SELECT, S31_RC_GATE_SELECT);
    else
        result = s31_worker_xtal_restore(&rc);

    assert(result == (fail_guard || bad_read ? -EIO : 0));
    assert(!strcmp(calls, events));
    assert(hardware == end && rc.expected[S31_ANA_OBS_CFG] == end);
    assert(rc.expected[S31_ANA_OBS_ROUTE] == 0x2004);
    if (!diagnosis) {
        assert(!message[0]);
        return;
    }
    assert(strstr(message, diagnosis));
    assert(strstr(message, "expected_route=00002004 "));
    assert(strstr(message, "post_failure_local_slack_us=-1000 "));
    assert(strstr(message, "post_failure_outer_slack_ms=-5 reserve_ms=20"));
}

int main(void)
{
    check(1, 0, 0xfeff, true, true, false, "GPTL", 0xfeff,
          "inverse=1 boundary=pre-guard store_attempted=0 actual_old=unread "
          "expected_old=0000feff expected_next=0000ffff expected_selector=0000feff ");
    check(2, 0, 0xfeff, true, true, false, "GRWGPTL", 0xffff,
          "inverse=1 boundary=post-guard store_attempted=1 actual_old=0000feff "
          "expected_old=0000feff expected_next=0000ffff expected_selector=0000ffff ");
    check(3, 0, 0xfeff, true, true, false, "GRWGGPTL", 0xffff,
          "inverse=2 boundary=pre-guard store_attempted=0 actual_old=unread "
          "expected_old=0000ffff expected_next=0000f7ff expected_selector=0000ffff ");
    check(0, 2, 0xfeff, true, true, false, "GRWGGRPTL", 0xffff,
          "inverse=2 boundary=old-mismatch store_attempted=0 actual_old=0000fffe "
          "expected_old=0000ffff expected_next=0000f7ff expected_selector=0000ffff ");
    check(4, 0, 0xfeff, true, true, false, "GRWGGRWGPTL", 0xf7ff,
          "inverse=2 boundary=post-guard store_attempted=1 actual_old=0000ffff "
          "expected_old=0000ffff expected_next=0000f7ff expected_selector=0000f7ff ");
    check(2, 0, 0xffff, true, true, false, "GRGPTL", 0xffff,
          "inverse=1 boundary=post-guard store_attempted=0 actual_old=0000ffff "
          "expected_old=0000ffff expected_next=0000ffff expected_selector=0000ffff ");
    check(0, 0, 0xfeff, true, true, false, "GRWGGRWG", 0xf7ff, NULL);
    check(2, 0, 0xfeff, false, true, false, "GRWGP", 0xffff, NULL);
    check(2, 0, 0xfeff, true, false, false, "GRWG", 0xffff, NULL);
    check(2, 0, 0xfeff, true, true, true, "GRWG", 0xffff, NULL);
    puts("D70-B2 SAR2/XTAL inverse model passed (10 cases)");
}
"""
with tempfile.TemporaryDirectory() as tmp:
    model = Path(tmp) / "model.c"
    binary = Path(tmp) / "model"
    model.write_text(opt_in + "\n" + prefix + helpers + tests)
    subprocess.run(["cc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(model), "-o", str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
