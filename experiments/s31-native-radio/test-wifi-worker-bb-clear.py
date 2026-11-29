#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract exact worker ioctl logic; simulated MMIO, never RF."""
import pathlib
import subprocess
import sys
import tempfile

root=pathlib.Path(sys.argv[1])
source=(root/"drivers/soc/esp32s31-wifi-irq.c").read_text()
uapi=(root/"include/uapi/linux/esp32s31-phy-worker.h").read_text()
fn=source[source.index("static long s31_worker_ioctl("):source.index("static const struct file_operations s31_worker_fops")]
prefix=r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define __user
typedef uint32_t u32;
typedef uint64_t u64;
#define U32_MAX UINT32_MAX
#define CAP_SYS_RAWIO 17
#define SYSTEM_RUNNING 1
#define S31_CAL_PREPARED 1
#define dev_info(...) ((void)0)
static int system_state=SYSTEM_RUNNING;
static int s31_icg_bench_lock;
struct pid { int id; };
static struct pid tg={1}, foreign={2};
static struct pid *current=&tg;
struct s31_phy_worker {
    struct pid *tgid;
    u64 generation;
    bool started, bb_read, bb_written, fe_read;
    u32 bb_value;
};
struct s31_runtime {
    bool closed;
    struct { struct { unsigned phase; struct {u64 generation;} live; } lease; } session;
    u64 deadline_ms;
};
struct backend {void *fe;};
struct s31_prepared_bench {
    struct s31_runtime *runtime;
    void *sys;
    struct backend *b;
    u32 held_fe[3];
    bool worker_write,worker_bb_checked;
    void *dev;
};
struct file {void *private_data;};
static u32 sys[0x34/4],fe[0x894/4];
static struct backend b={fe};
static struct s31_runtime r;
static struct s31_prepared_bench p={.runtime=&r,.sys=sys,.b=&b};
static struct s31_phy_worker w;
static struct file file={&w};
static struct s31_prepared_bench *s31_worker_backend=&p;
static struct s31_phy_worker *s31_worker_owner=&w;
static bool s31_icg_bench_fault,privileged;
static unsigned reads,writes,checks,bad_check,bad_read,now_calls,expire_at;
static u64 now;
static bool capable(int cap) {return cap==CAP_SYS_RAWIO && privileged;}
static struct pid *task_tgid(struct pid *task) {return task;}
static void mutex_lock(int *m){assert(!*m);*m=1;}
static void mutex_unlock(int *m){assert(*m);*m=0;}
static int copy_from_user(void *d,void *s,unsigned long n){if(!s)return 1;memcpy(d,s,n);return 0;}
static int copy_to_user(void *d,void *s,unsigned long n){if(!d)return 1;memcpy(d,s,n);return 0;}
static u64 s31_runtime_now_ms(struct s31_prepared_bench *x)
{assert(x==&p);if(++now_calls==expire_at)now=r.deadline_ms;return now;}
static int s31_runtime_verify(struct s31_runtime *x)
{assert(x==&r);return ++checks==bad_check?-EIO:0;}
static void s31_runtime_latch(struct s31_prepared_bench *x)
{assert(x==&p);s31_icg_bench_fault=true;}
static int s31_start_hold_locked(struct s31_prepared_bench *x)
{assert(x==&p);r.session.lease.phase=S31_CAL_PREPARED;r.session.lease.live.generation=1;r.deadline_ms=1000;return 0;}
static u32 readl(void *addr)
{assert(addr==sys+0x18/4||addr==fe+0x890/4);++reads;return *(u32 *)addr ^ (reads==bad_read);}
static void writel(u32 value,void *addr)
{assert(addr==sys+0x18/4 && value==0);++writes;*(u32*)addr=value;}
static void reset(void)
{
    memset(&r,0,sizeof(r));memset(&w,0,sizeof(w));
    w.tgid=&tg;current=&tg;privileged=true;s31_icg_bench_fault=false;
    p.worker_write=true;p.worker_bb_checked=false;p.held_fe[2]=fe[0x890/4]=0x00800050;
    sys[0x18/4]=0;s31_worker_backend=&p;s31_worker_owner=&w;
    reads=writes=checks=bad_check=bad_read=now_calls=expire_at=0;now=0;
}
static long call(unsigned int cmd,u32 *value);
"""
test=r"""
static long call(unsigned int cmd,u32 *value){return s31_worker_ioctl(&file,cmd,(unsigned long)value);}
static void start(void){assert(!call(S31_PHY_WORKER_START,NULL));}
static void ready(void){u32 x=99;reset();start();assert(!call(S31_PHY_WORKER_READ_BB,&x)&&x==0);reads=checks=now_calls=0;}
int main(void)
{
    u32 x=0,bad=2;
    ready();assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));assert(writes==1 && w.bb_written && p.worker_bb_checked);
    assert(!call(S31_PHY_WORKER_READ_FE,&x)&&x==0x00800050);
    assert(call(S31_PHY_WORKER_CLEAR_BB,&bad)==-EALREADY);
    assert(call(S31_PHY_WORKER_READ_FE,&x)==-EALREADY && writes==1);
    reset();assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ESTALE&&!writes);
    reset();start();x=0;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EINVAL&&!writes);
    ready();assert(call(S31_PHY_WORKER_CLEAR_BB,&bad)==-EINVAL&&!writes);
    ready();w.bb_value=2;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EINVAL&&!writes);
    ready();p.worker_write=false;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ENOTTY&&!writes);
    ready();current=&foreign;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EPERM&&!writes);
    ready();privileged=false;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EPERM&&!writes);
    ready();assert(call(S31_PHY_WORKER_CLEAR_BB,NULL)==-EFAULT&&!writes);
    ready();now=1000;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ESTALE&&!writes);
    ready();expire_at=2;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ESTALE&&!writes);
    ready();w.generation=2;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ESTALE&&!writes);
    ready();s31_worker_backend=NULL;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ENODEV&&!writes);
    for(unsigned i=1;i<=3;i++){
        ready();bad_check=i;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EIO && s31_icg_bench_fault);
        assert(writes==(i==3));assert(p.worker_bb_checked==(i==3));
    }
    for(unsigned i=1;i<=4;i++){
        ready();bad_read=i;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EIO && s31_icg_bench_fault);
        assert(writes==(i>=3));assert(p.worker_bb_checked==(i>=3));
    }
    ready();assert(call(S31_PHY_WORKER_READ_FE,&x)==-EINVAL&&!writes);
    ready();assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));fe[0x890/4]^=1;
    assert(call(S31_PHY_WORKER_READ_FE,&x)==-EIO&&s31_icg_bench_fault&&writes==1);
    puts("S31_WORKER_BB_CLEAR_MODEL_PASS 21 negative conditions; fixed zero store only");
}
"""
with tempfile.TemporaryDirectory(prefix="s31-worker-bb-") as tmp:
    path=pathlib.Path(tmp)
    (path/"test.c").write_text(prefix+uapi+fn+test)
    for flags in (["-O2"],["-O1","-g","-fsanitize=address,undefined","-fno-omit-frame-pointer","-no-pie"]):
        subprocess.run(["cc","-std=gnu11","-Wall","-Wextra","-Werror",*flags,str(path/"test.c"),"-o",str(path/"test")],check=True)
        subprocess.run([str(path/"test")],check=True)
