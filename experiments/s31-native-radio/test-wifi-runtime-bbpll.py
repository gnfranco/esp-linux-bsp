#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile exact kernel BBPLL transaction against deterministic fake MMIO."""
import pathlib
import subprocess
import sys
import tempfile

source = (pathlib.Path(sys.argv[1]) / "drivers/soc/esp32s31-wifi-irq.c").read_text()
enum = source[source.index("enum s31_ana_observed {"):source.index("/* A matching idle sample")]
func = source[source.index("static bool s31_runtime_bbpll_result("):source.index("static int s31_runtime_fe_sample(")]
prefix = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
typedef uint32_t u32;
#define __iomem
#define BIT(n) (UINT32_C(1) << (n))
#define GENMASK(h,l) ((UINT32_MAX >> (31-(h))) & (UINT32_MAX << (l)))
#define S31_ANA_DATE 0x3c
#define S31_ANA_DATE_ID 0x02411290
#define S31_ANA_CONF1 0x1c
#define S31_ANA_CONF2 0x20
#define S31_ANA_SLAVES GENMASK(15,2)
#define S31_ANA_BBPLL_SELECT BIT(7)
#define S31_ANA_BBPLL_STATUS 0x0866
#define S31_ANA_BUSY BIT(25)
#define s31_icg_bench_lock 0
#define lockdep_assert_held(x) ((void)0)
#define dev_info(...) ((void)0)
#define dev_err(...) ((void)0)
"""
mock = r"""
struct runtime { int unused; };
struct backend { void *ana, *pmu; };
struct s31_prepared_bench {
    struct backend *b;
    struct runtime *runtime;
    void *dev;
    u32 *held_ana;
    u32 ana_power_expected;
};
static u32 regs[16], pmu[0x210/4], held[S31_ANA_OBS_COUNT];
static struct backend b = {regs,pmu};
static struct runtime r;
static struct s31_prepared_bench p = {&b,&r,0,held,0x40000000};
static unsigned writes, checks, lose, bad_cmd, timeout_cmd, bad_final;
static unsigned cmd, poll_timeout, bad_selected_rw;
static u32 readl(void *addr) { return *(u32 *)addr; }
static void writel(u32 value, void *addr)
{
    writes++;
    if (addr == (void *)(regs+1)) {
        assert(value == 0x0866);
        cmd++;
        regs[1] = cmd == bad_cmd ? 0x00810866 : (0x00c00866 | ((cmd & 15u) << 16));
        if (cmd == timeout_cmd) poll_timeout = 1;
    } else {
        assert(addr == (void *)(regs+7));
        assert(value == 0xff7d || value == 0x2d);
        regs[7] = value;
        regs[3] = value == 0x2d ? 0x06000000 : 0x07000000;
        if (value != 0x2d && bad_selected_rw) regs[3] |= 1;
    }
}
#define readl_poll_timeout(addr, val, cond, a, b) \
    ((val) = readl(addr), poll_timeout || !(cond) ? -ETIMEDOUT : 0)
static int s31_runtime_verify(struct runtime *unused)
{
    (void)unused;
    return ++checks == lose ? -EIO : 0;
}
static bool s31_ana_idle(void *unused)
{
    (void)unused;
    return !((regs[0] | regs[1]) & BIT(25)) &&
           !(regs[11] & BIT(11)) && !(regs[5] & 6);
}
static int s31_prepared_ana_sample(struct s31_prepared_bench *unused, u32 *out)
{
    const unsigned off[] = {15,0,1,2,3,5,7,8,11};
    _Static_assert(sizeof(off) / sizeof(off[0]) == S31_ANA_OBS_SW0,
                   "legacy analog sample inventory");
    (void)unused;
    for (unsigned i=0;i<S31_ANA_OBS_COUNT;i++)
        out[i]=i<S31_ANA_OBS_SW0 ? regs[off[i]] : 0;
    if (bad_final) out[S31_ANA_OBS_TIMING0] ^= 1;
    return 0;
}
static void reset(void)
{
    memset(regs,0,sizeof(regs));
    writes=checks=lose=bad_cmd=timeout_cmd=bad_final=cmd=poll_timeout=bad_selected_rw=0;
    regs[15]=S31_ANA_DATE_ID; regs[2]=0x07000000; regs[3]=0x06000000;
    regs[5]=0x40000001; regs[7]=0x2d; regs[8]=4; regs[11]=0x42;
    pmu[0x208/4]=p.ana_power_expected=0x40000000;
    s31_prepared_ana_sample(&p,held);
}
"""
test = r"""
int main(void)
{
    unsigned i;
    const unsigned count_before[] = {0,1,2,2,3,3};
    reset();
    assert(s31_runtime_bbpll(&p)==0 && writes==4 && cmd==2 && checks==6);
    assert(regs[7]==0x2d && regs[1]==0x00c20866);
    assert(s31_runtime_bbpll(&p)==0 && writes==8 && cmd==4);
    for (i=1;i<=6;i++) {
        reset(); lose=i;
        assert(s31_runtime_bbpll(&p)==-EIO);
        assert(writes==count_before[i-1]);
    }
    for (i=0;i<S31_ANA_OBS_SW0;i++) {
        reset(); held[i]^=1;
        assert(s31_runtime_bbpll(&p)==-EIO && writes==0);
    }
    for (;i<S31_ANA_OBS_COUNT;i++) {
        reset(); held[i]^=1;
        assert(s31_runtime_bbpll(&p)==-EIO && writes==4);
    }
    for (i=1;i<=2;i++) {
        reset(); bad_cmd=i;
        assert(s31_runtime_bbpll(&p)==-EIO && writes==i+1);
        reset(); timeout_cmd=i;
        assert(s31_runtime_bbpll(&p)==-EIO && writes==i+1);
    }
    reset(); pmu[0x208/4]=0xc0000000;
    assert(s31_runtime_bbpll(&p)==-EIO && writes==0);
    reset(); p.ana_power_expected=0xc0000000;
    assert(s31_runtime_bbpll(&p)==-EIO && writes==0);
    reset(); pmu[0x208/4]=p.ana_power_expected=0xc0000000;
    assert(s31_runtime_bbpll(&p)==0 && writes==4 && cmd==2);
    reset(); bad_final=1;
    assert(s31_runtime_bbpll(&p)==-EIO && writes==4);
    reset(); regs[0]=BIT(25);
    assert(s31_runtime_bbpll(&p)==-EIO && writes==0);
    reset(); regs[11]|=BIT(11);
    assert(s31_runtime_bbpll(&p)==-EIO && writes==0);
    reset(); bad_selected_rw=1;
    assert(s31_runtime_bbpll(&p)==-EIO && writes==1);
    for (i=0;i<16;i++)
        assert(s31_runtime_bbpll_result(0x00c00866 | (i<<16)));
    for (i=0;i<32;i++)
        assert(s31_runtime_bbpll_result(0x00c00866 ^ BIT(i)) == (i>=16 && i<=19));
    puts("PASS: BBPLL 2 cycles, 6 grant boundaries, full sample comparison, 16 status values, 32 bit flips");
    return 0;
}
"""
with tempfile.TemporaryDirectory(prefix="s31-bbpll-") as tmp:
    path=pathlib.Path(tmp)
    (path/"test.c").write_text(prefix+enum+mock+func+test)
    for flags in (["-O2"],["-O1","-g","-fsanitize=address,undefined","-fno-omit-frame-pointer","-no-pie"]):
        subprocess.run(["cc","-std=gnu11","-Wall","-Wextra","-Werror",*flags,str(path/"test.c"),"-o",str(path/"test")],check=True)
        subprocess.run([str(path/"test")],check=True)
