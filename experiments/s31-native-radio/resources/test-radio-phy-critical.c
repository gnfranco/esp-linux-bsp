/* SPDX-License-Identifier: Apache-2.0 */
#define _GNU_SOURCE
#include "radio-phy-critical.h"
#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

static void cancel_off(void)
{
    assert(!pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL));
}
static void expect_abort(void (*fn)(void))
{
    pid_t pid = fork();
    assert(pid >= 0);
    if (!pid) { fn(); _exit(99); }
    int status;
    assert(waitpid(pid, &status, 0) == pid);
    assert(WIFSIGNALED(status) && WTERMSIG(status) == SIGABRT);
}
static void no_scope(void) { phy_i2c_enter_critical(); }
static void no_sdk_scope(void) { (void)phy_enter_critical(); }
static void no_scope_exit(void) { radio_phy_test_scope_exit(); }
static void double_scope(void) { radio_phy_test_scope_enter(); radio_phy_test_scope_enter(); }
static void unmatched(void) { radio_phy_test_scope_enter(); phy_i2c_exit_critical(); }
static void nested(void) { radio_phy_test_scope_enter(); phy_i2c_enter_critical(); phy_i2c_enter_critical(); }
static void wrong_family(void) { radio_phy_test_scope_enter(); phy_i2c_enter_critical(); phy_exit_critical(0); }
static void nested_sdk(void) { radio_phy_test_scope_enter(); (void)phy_enter_critical(); phy_i2c_enter_critical(); }
static void bad_token(void) { radio_phy_test_scope_enter(); (void)phy_enter_critical(); phy_exit_critical(1); }
static void early_exit(void) { radio_phy_test_scope_enter(); phy_i2c_enter_critical(); radio_phy_test_scope_exit(); }
static void *foreign(void *arg) { (void)arg; cancel_off(); radio_phy_test_scope_enter(); phy_i2c_exit_critical(); return NULL; }
static void foreign_exit(void)
{
    pthread_t t;
    radio_phy_test_scope_enter(); phy_i2c_enter_critical();
    assert(!pthread_create(&t,NULL,foreign,NULL));
    assert(!pthread_join(t,NULL));
}
static void *abandon(void *arg) { (void)arg; cancel_off(); radio_phy_test_scope_enter(); phy_i2c_enter_critical(); return NULL; }
static void owner_loss(void)
{
    pthread_t t;
    assert(!pthread_create(&t,NULL,abandon,NULL)); assert(!pthread_join(t,NULL));
    radio_phy_test_scope_enter(); phy_i2c_enter_critical();
}
static unsigned count;
static void *worker(void *arg)
{
    int cpu = *(int *)arg;
    cancel_off();
    if (cpu >= 0) {
        cpu_set_t set;
        CPU_ZERO(&set); CPU_SET(cpu,&set);
        assert(!sched_setaffinity(0,sizeof(set),&set));
        assert(sched_getcpu()==cpu);
    }
    radio_phy_test_scope_enter();
    for (unsigned i=0;i<10000;i++) {
        if (i&1) {
            phy_i2c_enter_critical(); ++count; phy_i2c_exit_critical();
        } else {
            uint32_t level=phy_enter_critical(); assert(level==0);
            ++count; phy_exit_critical(level);
        }
    }
    radio_phy_test_scope_exit();
    return NULL;
}
int main(int argc, char **argv)
{
    int cpu[2]={-1,-1};
    assert(argc==1 || (argc==2 && !strcmp(argv[1],"smp")));
    if (argc==2) { cpu[0]=0; cpu[1]=1; }
    cancel_off();
    void (*negative[])(void)={no_scope,no_sdk_scope,no_scope_exit,double_scope,
        unmatched,nested,wrong_family,nested_sdk,bad_token,early_exit,foreign_exit,owner_loss};
    for (unsigned i=0;i<sizeof(negative)/sizeof(*negative);i++) expect_abort(negative[i]);
    pthread_t t;
    assert(!pthread_create(&t,NULL,worker,&cpu[1]));
    worker(&cpu[0]);
    assert(!pthread_join(t,NULL) && count==20000);
    printf("S31_PHY_CRITICAL_CPU_ONLY_PASS increments=%u negatives=%zu smp=%d\n",
           count,sizeof(negative)/sizeof(*negative),argc==2);
}
