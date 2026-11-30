#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the actual isolated BBPLL comparison, using simulated MMIO."""
import pathlib
import subprocess
import sys
import tempfile

s = (pathlib.Path(sys.argv[1]) / "drivers/soc/esp32s31-wifi-irq.c").read_text()
defs = s[s.index("#define S31_ANA_DATE"):s.index("static bool s31_ana_idle(")]
enum = s[s.index("enum s31_ana_observed {"):s.index("/* A matching idle sample")]
ref = s[s.index("static bool s31_runtime_bbpll_result("):s.index("static bool s31_runtime_ana_step(")]
fn = s[s.index("static bool s31_bbpll_compare_time("):s.index("static int s31_start_hold_locked(", s.index("static bool s31_bbpll_compare_time("))]
prefix = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
typedef uint32_t u32;
typedef uint64_t u64;
#define __iomem
#define BIT(n) (UINT32_C(1) << (n))
#define GENMASK(h,l) ((UINT32_MAX >> (31-(h))) & (UINT32_MAX << (l)))
#define s31_icg_bench_lock 0
#define lockdep_assert_held(x) ((void)0)
#define dev_info(...) ((void)0)
#define dev_err(...) ((void)0)
#define ARRAY_SIZE(x) (sizeof(x)/sizeof((x)[0]))
"""
mock = r"""
struct runtime { u64 deadline_ms; };
struct backend { void *ana; };
struct s31_prepared_bench {
    struct backend *b;
    struct runtime *runtime;
    void *dev;
    u32 held_ana[S31_ANA_OBS_COUNT];
    bool runtime_bbpll_m0,bbpll_route_attempted;
    u32 ana_power_expected,bbpll_compare_latch[2];
};
static u32 regs[16];
static struct backend b={regs};
static struct runtime r;
static struct s31_prepared_bench p={.b=&b,.runtime=&r};
static unsigned writes,checks,lose,corrupt_at,cmd,bad_cmd,timeout_cmd,
                mismatch_cmd,expire_at,time_calls,timeout;
static unsigned timing_at,timing_bit;
static u64 now;
static const unsigned offsets[]={15,0,1,2,3,5,7,8,11,9,10,4};
_Static_assert(ARRAY_SIZE(offsets)==S31_ANA_OBS_COUNT,"sample inventory");
static const unsigned locations[]={7,1,1,7,8,7,0,0,7,8};
static const u32 values[]={0xff7d,0x0866,0x0866,0x2d,0x204,
                            0xff7d,0x0866,0x0866,0x2d,4};
static u32 readl(void *addr){return *(u32 *)addr;}
static u64 s31_runtime_now_ms(struct s31_prepared_bench *x)
{
    assert(x==&p);
    if(++time_calls==expire_at) now=r.deadline_ms;
    return now;
}
static int s31_prepared_ana_sample(struct s31_prepared_bench *x,u32 *out)
{
    assert(x==&p);
    if(++checks==lose)return -EIO;
    for(unsigned i=0;i<S31_ANA_OBS_COUNT;i++)out[i]=regs[offsets[i]];
    if(checks==corrupt_at)out[S31_ANA_OBS_ARB]^=1;
    if(checks==timing_at)out[S31_ANA_OBS_TIMING1]^=BIT(timing_bit);
    return 0;
}
static void writel(u32 value,void *addr)
{
    unsigned slot=writes%10;
    assert(writes<30 && addr==regs+locations[slot] && value==values[slot]);
    assert(now<r.deadline_ms);
    writes++;
    unsigned off=(u32 *)addr-regs;
    if(off==0||off==1){
        assert(regs[7]==0xff7d && (off==0)==(regs[8]==0x204));
        assert(!(value&(BIT(24)|BIT(26))));
        ++cmd;
        regs[off]=cmd==bad_cmd?0x00810866:cmd==mismatch_cmd?0x00c20866:0x00c10866;
        if(cmd==timeout_cmd)timeout=1;
    }else{
        regs[off]=value;
        if(off==7)regs[3]=value==0xff7d?0x07000000:0x06000000;
    }
    if(off==8 && value==0x204)assert(p.bbpll_route_attempted);
}
#define readl_poll_timeout(addr,val,cond,a,b) \
 ((val)=readl(addr),timeout||!(cond)?-ETIMEDOUT:0)
static void reset(void)
{
    memset(regs,0,sizeof(regs));
    memset(&p,0,sizeof(p));p.b=&b;p.runtime=&r;
    p.runtime_bbpll_m0=true;p.ana_power_expected=0xc0000000;
    writes=checks=lose=corrupt_at=cmd=bad_cmd=timeout_cmd=mismatch_cmd=expire_at=time_calls=timeout=0;
    timing_at=timing_bit=0;
    now=0;r.deadline_ms=1000;
    regs[15]=S31_ANA_DATE_ID;regs[2]=0x07000000;regs[3]=0x06000000;
    regs[5]=0x40000001;regs[7]=0x2d;regs[8]=4;regs[11]=0x42;
    s31_prepared_ana_sample(&p,p.held_ana);checks=0;
}
"""
test = r"""
int main(void)
{
    reset();
    assert(!s31_runtime_bbpll_compare(&p));
    assert(writes==10 && cmd==4 && !p.bbpll_route_attempted);
    assert(regs[0]==0x00c10866 && regs[1]==0x00c10866);
    assert(regs[7]==0x2d && regs[8]==4);
    unsigned total_checks=checks,total_time=time_calls;
    assert(!s31_runtime_bbpll_compare(&p));
    assert(writes==20 && cmd==8);
    assert(!s31_runtime_bbpll_compare(&p));
    assert(writes==30 && cmd==12);
    for(unsigned i=1;i<=total_checks;i++){
        reset();lose=i;assert(s31_runtime_bbpll_compare(&p)==-EIO);
        assert(writes<10 || i==total_checks);
        assert(!p.bbpll_compare_latch[0] && !p.bbpll_compare_latch[1]);
        assert(p.bbpll_route_attempted==(writes>=5));
        reset();corrupt_at=i;assert(s31_runtime_bbpll_compare(&p)==-EIO);
        assert(!p.bbpll_compare_latch[0] && !p.bbpll_compare_latch[1]);
    }
    for(unsigned i=1;i<=total_checks;i++){
        for(unsigned bit=0;bit<32;bit++){
            if(bit==24)continue;
            reset();timing_at=i;timing_bit=bit;
            assert(s31_runtime_bbpll_compare(&p)==-EIO);
        }
    }
    reset();timing_at=1;timing_bit=24;
    assert(s31_runtime_bbpll_compare(&p)==-EIO && !writes);
    puts("BBPLL_TIMING_NEGATIVE_PASS all 31 non-exempt bits at every boundary; idle bit24 refused");
    for(unsigned i=1;i<=total_time;i++){
        reset();expire_at=i;assert(s31_runtime_bbpll_compare(&p)==-EIO);
        assert(!p.bbpll_compare_latch[0] && !p.bbpll_compare_latch[1]);
    }
    for(unsigned i=1;i<=4;i++){
        reset();bad_cmd=i;assert(s31_runtime_bbpll_compare(&p)==-EIO);
        reset();timeout_cmd=i;assert(s31_runtime_bbpll_compare(&p)==-EIO);
        reset();mismatch_cmd=i;assert(s31_runtime_bbpll_compare(&p)==-EIO);
    }
    for(unsigned i=0;i<S31_ANA_OBS_COUNT;i++){
        reset();p.held_ana[i]^=1;assert(s31_runtime_bbpll_compare(&p)==-EIO && !writes);
    }
    reset();p.ana_power_expected=0x40000000;assert(s31_runtime_bbpll_compare(&p)==-EIO && !writes);
    reset();p.runtime_bbpll_m0=false;assert(s31_runtime_bbpll_compare(&p)==-EIO && !writes);
    reset();p.bbpll_route_attempted=true;assert(s31_runtime_bbpll_compare(&p)==-EIO && !writes);
    reset();assert(!s31_runtime_bbpll_compare(&p));regs[0]^=1;
    s31_prepared_ana_sample(&p,p.held_ana);
    assert(s31_runtime_bbpll_compare(&p)==-EIO && writes==10);
    printf("BBPLL_MASTER_COMPARE_MODEL_PASS 3 cycles, %u grant/drift boundaries, %u expiry boundaries, 12 command faults, %u admission faults\n",total_checks,total_time,(unsigned)S31_ANA_OBS_COUNT+4);
    return 0;
}
"""
with tempfile.TemporaryDirectory(prefix="s31-bbpll-compare-") as tmp:
    path = pathlib.Path(tmp)
    (path/"test.c").write_text(prefix+defs+enum+mock+ref+fn+test)
    for flags in (["-O2"],["-O1","-g","-fsanitize=address,undefined","-fno-omit-frame-pointer","-no-pie"]):
        subprocess.run(["cc","-std=gnu11","-Wall","-Wextra","-Werror",*flags,str(path/"test.c"),"-o",str(path/"test")],check=True)
        subprocess.run([str(path/"test")],check=True)
