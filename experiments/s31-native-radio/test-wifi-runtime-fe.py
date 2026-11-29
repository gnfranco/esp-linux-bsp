#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the exact FE observation routine against fake MMIO."""
import pathlib
import subprocess
import sys
import tempfile

source = (pathlib.Path(sys.argv[1]) / "drivers/soc/esp32s31-wifi-irq.c").read_text()
func = source[source.index("static int s31_runtime_fe_sample("):
              source.index("static void s31_runtime_fe_log(")]
prefix = r"""
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;
#define U32_MAX UINT32_MAX
#define ARRAY_SIZE(x) (sizeof(x)/sizeof((x)[0]))
#define lockdep_assert_held(x) ((void)0)
struct backend { void *fe; };
struct s31_prepared_bench { struct backend *b; void *runtime; };
static u32 regs[0x894/4];
static struct backend b={regs};
static struct s31_prepared_bench p={&b,0};
static unsigned reads, checks, bad_check, bad_read, drift_read;
static u32 readl(void *addr)
{
    size_t off=(unsigned char *)addr-(unsigned char *)regs;
    assert(off==0x1c || off==0x28 || off==0x890);
    ++reads;
    if (reads==bad_read) return U32_MAX;
    return *(u32 *)addr ^ (reads==drift_read);
}
static int s31_runtime_verify(void *ctx)
{
    (void)ctx;
    return ++checks==bad_check ? -EIO : 0;
}
static void reset(void)
{
    b.fe=regs;
    reads=checks=bad_check=bad_read=drift_read=0;
    regs[0x1c/4]=0x1234; regs[0x28/4]=0x100; regs[0x890/4]=0x800;
}
"""
test = r"""
int main(void)
{
    u32 out[3];
    reset();
    assert(!s31_runtime_fe_sample(&p,out));
    assert(reads==6 && checks==2 && out[0]==0x1234 && out[1]==0x100 && out[2]==0x800);
    reset(); b.fe=0;
    assert(s31_runtime_fe_sample(&p,out)==-EAGAIN && !reads && !checks);
    reset(); bad_check=1;
    assert(s31_runtime_fe_sample(&p,out)==-EAGAIN && !reads);
    reset(); bad_check=2;
    assert(s31_runtime_fe_sample(&p,out)==-EIO && reads==6);
    for (unsigned i=1;i<=6;i++) {
        reset(); bad_read=i;
        assert(s31_runtime_fe_sample(&p,out)<0 && reads==i);
    }
    for (unsigned i=4;i<=6;i++) {
        reset(); drift_read=i;
        assert(s31_runtime_fe_sample(&p,out)==-EAGAIN && reads==i);
    }
    reset(); regs[0x28/4]=0;
    assert(!s31_runtime_fe_sample(&p,out) && out[1]==0);
    puts("S31_RUNTIME_FE_MODEL_PASS 12 negative cases; observation not RF grant");
}
"""
with tempfile.TemporaryDirectory(prefix="s31-fe-") as tmp:
    path=pathlib.Path(tmp)
    (path/"test.c").write_text(prefix+func+test)
    for flags in (["-O2"],["-O1","-g","-fsanitize=address,undefined","-fno-omit-frame-pointer","-no-pie"]):
        subprocess.run(["cc","-std=gnu11","-Wall","-Wextra","-Werror",*flags,str(path/"test.c"),"-o",str(path/"test")],check=True)
        subprocess.run([str(path/"test")],check=True)
