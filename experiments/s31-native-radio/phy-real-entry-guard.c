/* SPDX-License-Identifier: Apache-2.0 */
/* CPU-only real PHY entry preflight. No /dev/mem, MMIO or RF access. */
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <ucontext.h>
#include <unistd.h>
#include "esp_phy_init.h"
#include "cal-entry-decl.h"
#include "resources/radio-phy-critical.h"
#include "resources/radio-phy-service.h"

#define PAGE 4096u
#define ENTRY 0x2f801000u
#define BODY  0x2f824000u
#define STATE 0x2f07f000u
#define MMIO  0x20109000u
#define EXPECTED_FAULT 0x20109c18u

extern unsigned char phy_param[492];
extern const esp_phy_init_data_t phy_init_data;
static const unsigned char entries[]={0x6f,0x30,0x52,0x09,0x6f,0x30,0x72,0x08};
static const unsigned char bodies[]={
    0xb7,0x07,0x08,0x2f,0x03,0xa5,0xc7,0xc3,0x82,0x80,
    0xb7,0x07,0x08,0x2f,0x23,0xa0,0xa7,0xc4,0x82,0x80
};
static const uint32_t table[13]={
    0x2f829f18,0x2f829f1a,0x2f829f84,0x2f829fc0,0x2f8244fe,
    0x2f8278b0,0x2f825dc8,0x2f825ecc,0x2f825f7c,0x2f82711c,
    0x2f827392,0x2f8266da,0x2f8288de
};
struct guarded_cal {
    _Alignas(16) uint8_t before[16];
    _Alignas(16) esp_phy_calibration_data_t data;
    uint8_t after[16];
};
static struct guarded_cal cal;
static esp_phy_init_data_t input;
static volatile sig_atomic_t armed;
static void fault(int sig, siginfo_t *si, void *ctx)
{
    ucontext_t *uc=ctx;
    uintptr_t pc=uc->uc_mcontext.__gregs[0];
    uintptr_t expected=(uintptr_t)register_chipv7_phy+0x6c;
    if (armed && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
        (uintptr_t)si->si_addr==EXPECTED_FAULT && pc==expected) {
        static const char marker[]="S31_REAL_ENTRY_FIRST_MMIO_GUARD_PASS\n";
        (void)write(STDOUT_FILENO,marker,sizeof(marker)-1);
        _exit(77);
    }
    _exit(78);
}
static unsigned char *map(uintptr_t addr,int prot)
{
    void *want=(void *)addr;
    void *got=mmap(want,PAGE,prot,MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED_NOREPLACE,-1,0);
    if(got!=want) {
        if(got!=MAP_FAILED) munmap(got,PAGE);
        return NULL;
    }
    return got;
}
static int child(unsigned cpu)
{
    cpu_set_t set;
    CPU_ZERO(&set); CPU_SET(cpu,&set);
    if(sched_setaffinity(0,sizeof(set),&set)||sched_getcpu()!=(int)cpu)
        return 2;
    if(pthread_setcancelstate(PTHREAD_CANCEL_DISABLE,NULL))
        return 3;
    unsigned char *e=map(ENTRY,PROT_READ|PROT_WRITE);
    unsigned char *b=map(BODY,PROT_READ|PROT_WRITE);
    unsigned char *s=map(STATE,PROT_READ|PROT_WRITE);
    if(!e||!b||!s||!map(MMIO,PROT_NONE))
        return 4;
    memcpy(e+0x1f8,entries,sizeof(entries));
    memcpy(b+0xa82,bodies,sizeof(bodies));
    memcpy(s+0x944,table,sizeof(table));
    uint32_t ptr=STATE+0x944;
    memcpy(s+0xc3c,&ptr,sizeof(ptr));
    if(mprotect(e,PAGE,PROT_READ|PROT_EXEC)||
       mprotect(b,PAGE,PROT_READ|PROT_EXEC))
        return 5;
    __builtin___clear_cache((char *)e,(char *)e+PAGE);
    __builtin___clear_cache((char *)b,(char *)b+PAGE);
    struct sigaction sa={0};
    sa.sa_sigaction=fault;sa.sa_flags=SA_SIGINFO;
    sigemptyset(&sa.sa_mask);
    if(sigaction(SIGSEGV,&sa,NULL))
        return 6;
    memset(&cal,0,sizeof(cal));
    memset(cal.before,0x5a,sizeof(cal.before));
    memset(cal.after,0xa5,sizeof(cal.after));
    /* Synthetic six-byte unicast MAC and SDK power fixture, never RF. */
    const uint8_t mac[6]={0x10,1,2,3,4,5};
    memcpy(cal.data.mac,mac,6);
    memcpy(&input,&phy_init_data,sizeof(input));
    if(!radio_phy_clock_init(40000000))
        return 7;
    radio_phy_test_scope_enter();
    printf("S31_REAL_ENTRY_CPU cpu=%u\n",cpu);
    fflush(stdout);
    alarm(5);
    armed=1;
    (void)register_chipv7_phy(&input,&cal.data,PHY_RF_CAL_FULL);
    armed=0;
    return 8; /* Return instead of expected trap is failure. */
}
int main(void)
{
    _Static_assert(sizeof(esp_phy_init_data_t)==128,"init ABI");
    _Static_assert(sizeof(esp_phy_calibration_data_t)==1904,"cal ABI");
    setvbuf(stdout,NULL,_IONBF,0);
    for(unsigned i=0;i<2;i++){
        pid_t pid=fork();int status;
        if(pid<0) return 1;
        if(!pid) _exit(child(i));
        if(waitpid(pid,&status,0)!=pid||!WIFEXITED(status)||WEXITSTATUS(status)!=77)
            return 2;
    }
    puts("S31_REAL_ENTRY_GUARDED_BOTH_HARTS_PASS");
    puts("RF_EXECUTION_ALLOWED=false");
    return 0;
}
