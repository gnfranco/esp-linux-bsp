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
#ifdef S31_WORKER_MEDIATED
#include <fcntl.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include "worker-uapi.h"
#endif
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
#define FE_PAGE 0x20100000u
#define FE_FAULT 0x20100890u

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
#ifdef S31_WORKER_MEDIATED
static int worker_fd;
static volatile uint32_t observed_word;
static volatile sig_atomic_t loaded;
#ifdef S31_WORKER_WRITE
extern void phy_force_txrx_off_new(int);
static volatile sig_atomic_t stored, fe_loaded;
static volatile uint32_t fe_word;
#ifdef S31_WORKER_FE_OFF
static volatile sig_atomic_t fe_stage, delays;
#ifdef S31_WORKER_FREQ
extern void phy_get_xtal_freq(void);
static volatile sig_atomic_t freq_stage;
#ifdef S31_WORKER_XTAL
static volatile sig_atomic_t xtal_stage;
#ifdef S31_WORKER_RF_PREFIX
extern void phy_rf_init(void);
static volatile sig_atomic_t rf_stage;
static volatile uint32_t rf_word;
#ifdef S31_WORKER_BIAS_VENDOR
extern void phy_bias_reg_set(int);
extern void phy_open_i2c_xpd_new(int);
static volatile sig_atomic_t vendor_reg0_staged;
#endif
#endif
#endif
#endif
#endif
#endif

/* Direct Linux syscall, no libc locks or allocation in signal context. */
static long worker_command(unsigned long cmd, uint32_t *value)
{
    register long a0 __asm__("a0")=worker_fd;
    register long a1 __asm__("a1")=cmd;
    register long a2 __asm__("a2")=(long)value;
    register long a7 __asm__("a7")=SYS_ioctl;
    __asm__ volatile("ecall" : "+r"(a0) : "r"(a1),"r"(a2),"r"(a7) : "memory");
    return a0;
}
#endif
static void fault(int sig, siginfo_t *si, void *ctx)
{
    ucontext_t *uc=ctx;
    uintptr_t pc=uc->uc_mcontext.__gregs[0];
    uintptr_t expected=(uintptr_t)register_chipv7_phy+0x6c;
    if (armed && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
        (uintptr_t)si->si_addr==EXPECTED_FAULT && pc==expected) {
#ifdef S31_WORKER_MEDIATED
        uint32_t value;
        if(loaded || worker_command(S31_PHY_WORKER_READ_BB,&value))
            _exit(79);
        observed_word=value;
        loaded=1;
        uc->uc_mcontext.__gregs[15]=value; /* emulate lw a5 */
        uc->uc_mcontext.__gregs[0]=pc+4;
        return;
#else
        static const char marker[]="S31_REAL_ENTRY_FIRST_MMIO_GUARD_PASS\n";
        (void)write(STDOUT_FILENO,marker,sizeof(marker)-1);
        _exit(77);
#endif
    }
#ifdef S31_WORKER_MEDIATED
    if(armed && loaded && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==EXPECTED_FAULT && pc==expected+12 &&
       (uint32_t)uc->uc_mcontext.__gregs[15]==(observed_word & ~2u)) {
#ifdef S31_WORKER_WRITE
        uint32_t value=(uint32_t)uc->uc_mcontext.__gregs[15], bad=2;
        if(stored || value || worker_command(S31_PHY_WORKER_CLEAR_BB,&bad)!=-EINVAL ||
           worker_command(S31_PHY_WORKER_CLEAR_BB,&value) ||
           worker_command(S31_PHY_WORKER_CLEAR_BB,&value)!=-EALREADY)
            _exit(80);
        stored=1;
        uc->uc_mcontext.__gregs[0]=pc+4;
        return;
#else
        static const char marker[]="S31_REAL_ENTRY_MEDIATED_LOAD_STORE_GUARD_PASS\n";
        (void)write(STDOUT_FILENO,marker,sizeof(marker)-1);
        _exit(77);
#endif
    }
#ifdef S31_WORKER_WRITE
    uintptr_t fe=(uintptr_t)phy_force_txrx_off_new;
    if(armed && stored && !fe_loaded && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==FE_FAULT && pc==fe+0x32) {
        uint32_t value;
        if(worker_command(S31_PHY_WORKER_READ_FE,&value))
            _exit(81);
        fe_word=value;fe_loaded=1;
        uc->uc_mcontext.__gregs[14]=value; /* lw a4 */
        uc->uc_mcontext.__gregs[0]=pc+4;
        return;
    }
#ifdef S31_WORKER_FE_OFF
    if(armed && fe_loaded && !fe_stage && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==FE_FAULT && pc==fe+0x4a) {
        uint32_t value=(uint32_t)uc->uc_mcontext.__gregs[14], bad=0x00800a50;
        if(value!=0x00800850 || worker_command(S31_PHY_WORKER_FORCE_FE,&bad)!=-EINVAL ||
           worker_command(S31_PHY_WORKER_FORCE_FE,&value))
            _exit(82);
        fe_stage=1;
        uc->uc_mcontext.__gregs[0]=pc+4;
        return;
    }
    /* The kernel performed the exact 1us delay before returning the store.
     * Replace only the matching ROM call, never execute a physical ROM body. */
    if(armed && fe_stage && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==0x2f80003c && pc==0x2f80003c &&
       uc->uc_mcontext.__gregs[10]==1) {
        uintptr_t ra=uc->uc_mcontext.__gregs[1];
        if(fe_stage==1 && !delays && ra==fe+0x56) {
            delays=1;uc->uc_mcontext.__gregs[0]=ra;return;
        }
        if(fe_stage==2 && delays==1 && ra==fe+0x74) {
#ifdef S31_WORKER_FREQ
            delays=2;uc->uc_mcontext.__gregs[0]=ra;return;
#else
            static const char marker[]="S31_REAL_ENTRY_FE_FORCE_OFF_PASS\n";
            (void)write(STDOUT_FILENO,marker,sizeof(marker)-1);
            _exit(77);
#endif
        }
        _exit(83);
    }
    if(armed && fe_stage==1 && delays==1 && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==FE_FAULT && pc==fe+0x56) {
        uint32_t value;
        if(worker_command(S31_PHY_WORKER_READ_FE,&value)||value!=0x00800850)
            _exit(84);
        fe_word=value;
        uc->uc_mcontext.__gregs[15]=value;
        uc->uc_mcontext.__gregs[0]=pc+4;
        return;
    }
    if(armed && fe_stage==1 && delays==1 && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==FE_FAULT && pc==fe+0x68) {
        uint32_t value=(uint32_t)uc->uc_mcontext.__gregs[15];
        if(value!=0x00800a50 || worker_command(S31_PHY_WORKER_FORCE_FE,&value))
            _exit(85);
        fe_stage=2;
        uc->uc_mcontext.__gregs[0]=pc+4;
        return;
    }
#ifdef S31_WORKER_FREQ
    /* Three unimplemented ROM entries on the private RX page contain
     * only zero/illegal instructions. Check the exact call site and order.
     * The kernel performs the restricted physical operation, not ROM code.
     */
    if(armed && fe_stage==2 && delays==2 && sig==SIGILL &&
#ifdef S31_WORKER_RF_PREFIX
       freq_stage<3 &&
#endif
       si->si_code==ILL_ILLOPC && (uintptr_t)si->si_addr==pc) {
        uintptr_t ra=uc->uc_mcontext.__gregs[1];
        uintptr_t entry=(uintptr_t)register_chipv7_phy;
        unsigned long cmd=0;
        if(!freq_stage && pc==0x2f80127c && ra==entry+0x8c)
            cmd=S31_PHY_WORKER_FREQ_RESET;
        else if(freq_stage==1 && pc==0x2f8012ac && ra==entry+0x94)
            cmd=S31_PHY_WORKER_FREQ_DISABLE;
        else if(freq_stage==2 && pc==0x2f80122c && ra==entry+0x9c)
            cmd=S31_PHY_WORKER_ANA_IDLE;
        if(!cmd || worker_command(cmd,NULL) ||
           worker_command(cmd,NULL)!=-EINVAL)
            _exit(86);
        freq_stage++;
        uc->uc_mcontext.__gregs[0]=ra;
        return;
    }
    if(armed && freq_stage==3 && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==0x2010f028 &&
       pc==(uintptr_t)phy_get_xtal_freq+0x2a) {
        const unsigned char *data=(const unsigned char *)&input;
        if(phy_param[78]!=data[0] || phy_param[79]!=0 ||
           uc->uc_mcontext.__gregs[10]!=40)
            _exit(87);
        for(unsigned i=0;i<18;i++)
            if(phy_param[80+i]!=data[2+i]) _exit(87);
        for(unsigned i=0;i<16;i++)
            if(cal.before[i]!=0x5a || cal.after[i]!=0xa5) _exit(87);
#ifdef S31_WORKER_XTAL
        uint32_t value;
        if(xtal_stage || worker_command(S31_PHY_WORKER_READ_XTAL,&value) || value!=39)
            _exit(88);
        xtal_stage=1;
        uc->uc_mcontext.__gregs[15]=value;
        uc->uc_mcontext.__gregs[0]=pc+2;
        return;
#else
        static const char marker[]="S31_REAL_ENTRY_FREQ_ANA_IDLE_INIT_PASS\n";
        (void)write(STDOUT_FILENO,marker,sizeof(marker)-1);
        _exit(77);
#endif
    }
#ifdef S31_WORKER_XTAL
    if(armed && xtal_stage==1 && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==0x2010f028 &&
       pc==(uintptr_t)phy_get_xtal_freq+0x3a) {
        uint32_t value=(uint32_t)uc->uc_mcontext.__gregs[10],bad=38;
        if(value!=39 || worker_command(S31_PHY_WORKER_SET_XTAL,&bad)!=-EINVAL ||
           worker_command(S31_PHY_WORKER_SET_XTAL,&value) ||
           worker_command(S31_PHY_WORKER_SET_XTAL,&value)!=-EALREADY)
            _exit(89);
        xtal_stage=2;
        uc->uc_mcontext.__gregs[0]=pc+2;
        return;
    }
    if(armed && xtal_stage==2 && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==0x20100800 &&
       pc==(uintptr_t)register_chipv7_phy+0xf6 &&
       phy_param[79]==0) {
#ifdef S31_WORKER_RF_PREFIX
        uint32_t value;
        if(rf_stage || worker_command(S31_PHY_WORKER_READ_RF,&value) ||
           value==UINT32_MAX || (value&4))
            _exit(90);
        rf_word=value;rf_stage=1;
        uc->uc_mcontext.__gregs[15]=value;
        uc->uc_mcontext.__gregs[0]=pc+4;
        return;
#else
        static const char marker[]="S31_REAL_ENTRY_XTAL_PRE_RF_PASS\n";
        (void)write(STDOUT_FILENO,marker,sizeof(marker)-1);
        _exit(77);
#endif
    }
#ifdef S31_WORKER_RF_PREFIX
    if(armed && rf_stage==1 && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==0x20100800 &&
       pc==(uintptr_t)register_chipv7_phy+0x102) {
        uint32_t value=(uint32_t)uc->uc_mcontext.__gregs[15],bad=rf_word;
        if(value!=(rf_word|4u) || worker_command(S31_PHY_WORKER_SET_RF,&bad)!=-EINVAL ||
           worker_command(S31_PHY_WORKER_SET_RF,&value) ||
           worker_command(S31_PHY_WORKER_SET_RF,&value)!=-EALREADY)
            _exit(91);
        rf_stage=2;
        uc->uc_mcontext.__gregs[0]=pc+4;
        return;
    }
    if(armed && rf_stage==2 && sig==SIGILL && si->si_code==ILL_ILLOPC &&
       (uintptr_t)si->si_addr==0x2f80131c && pc==0x2f80131c &&
       (uintptr_t)uc->uc_mcontext.__gregs[1]==(uintptr_t)phy_rf_init+0xe) {
#ifdef S31_WORKER_CLOCK_AUDIT
        if(worker_command(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL) ||
           worker_command(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL)!=-EALREADY)
            _exit(92);
#ifdef S31_WORKER_FE_CLOCK
        long rc=worker_command(S31_PHY_WORKER_FE_CLOCK,NULL);
        if(rc==-EOPNOTSUPP) {
            static const char ambiguous[]="S31_BB80_AMBIGUOUS_NO_WRITE\n";
            (void)write(STDOUT_FILENO,ambiguous,sizeof(ambiguous)-1);
        } else if(rc || worker_command(S31_PHY_WORKER_FE_CLOCK,NULL)!=-EALREADY)
            _exit(93);
        else {
            static const char passed[]="S31_FE_CLOCK_TRANSITION_PASS\n";
            (void)write(STDOUT_FILENO,passed,sizeof(passed)-1);
#ifdef S31_WORKER_CLOCK_PAIR
            if(worker_command(S31_PHY_WORKER_CLOCK_PAIR,NULL) ||
               worker_command(S31_PHY_WORKER_CLOCK_PAIR,NULL)!=-EALREADY)
                _exit(94);
            static const char pair[]="S31_CLOCK_PAIR_TRANSITION_PASS\n";
            (void)write(STDOUT_FILENO,pair,sizeof(pair)-1);
#ifdef S31_WORKER_BIAS_READ
            if(worker_command(S31_PHY_WORKER_BIAS_READ,NULL) ||
               worker_command(S31_PHY_WORKER_BIAS_READ,NULL)!=-EALREADY)
                _exit(95);
            static const char bias[]="S31_BIAS_READ_PASS\n";
            (void)write(STDOUT_FILENO,bias,sizeof(bias)-1);
#ifdef S31_WORKER_BIAS_VENDOR
            /* Substitute only the qualified FE/BB clock prefix. */
            rf_stage=3;
            uc->uc_mcontext.__gregs[0]=uc->uc_mcontext.__gregs[1];
            return;
#endif
#ifdef S31_WORKER_BIAS_TEST
            if(worker_command(S31_PHY_WORKER_BIAS_TEST,NULL) ||
               worker_command(S31_PHY_WORKER_BIAS_TEST,NULL)!=-EALREADY)
                _exit(96);
            static const char trial[]="S31_BIAS_TEST_PASS\n";
            (void)write(STDOUT_FILENO,trial,sizeof(trial)-1);
#ifdef S31_WORKER_BIAS_CTRL
            if(worker_command(S31_PHY_WORKER_BIAS_BIT1,NULL)!=-ENOTTY ||
               worker_command(S31_PHY_WORKER_BIAS_CTRL,NULL) ||
               worker_command(S31_PHY_WORKER_BIAS_CTRL,NULL)!=-EALREADY)
                _exit(98);
            static const char control[]="S31_BIAS_CONTROL_PASS\n";
            (void)write(STDOUT_FILENO,control,sizeof(control)-1);
#endif
#ifdef S31_WORKER_BIAS_BIT1
            if(worker_command(S31_PHY_WORKER_BIAS_BIT1,NULL) ||
               worker_command(S31_PHY_WORKER_BIAS_BIT1,NULL)!=-EALREADY)
                _exit(97);
            static const char bit1[]="S31_BIAS_BIT1_PASS\n";
            (void)write(STDOUT_FILENO,bit1,sizeof(bit1)-1);
#endif
#endif
#endif
#endif
        }
#endif
#endif
#ifdef S31_WORKER_BIAS_VENDOR
        _exit(99);
#else
        static const char marker[]="S31_REAL_ENTRY_RF_PREFIX_PASS\n";
        (void)write(STDOUT_FILENO,marker,sizeof(marker)-1);
        _exit(77);
#endif
    }
#ifdef S31_WORKER_BIAS_VENDOR
    uintptr_t ra=uc->uc_mcontext.__gregs[1];
    unsigned long a0=uc->uc_mcontext.__gregs[10];
    if(armed && sig==SIGILL && si->si_code==ILL_ILLOPC &&
       (uintptr_t)si->si_addr==pc) {
        if(rf_stage==3 && pc==0x2f801420 && ra==(uintptr_t)phy_rf_init+0x18 && a0==1) {
            /* This ROM call selects the mode already required by CLOCK_PAIR. */
            rf_stage=4;
            uc->uc_mcontext.__gregs[0]=ra;
            return;
        }
        if(pc==0x2f8012f4 && a0==0x6a && uc->uc_mcontext.__gregs[11]==1) {
            unsigned long reg=uc->uc_mcontext.__gregs[12];
            unsigned long value=uc->uc_mcontext.__gregs[13];
            if(rf_stage==4 && ra==(uintptr_t)phy_bias_reg_set+0x18 &&
               reg==0 && value==0xaf) {
                /* Stage the validated reg0 command without issuing a store. */
                vendor_reg0_staged=(value<<16)|(reg<<8)|a0;
                rf_stage=5;
                uc->uc_mcontext.__gregs[0]=ra;
                return;
            }
            if(rf_stage==5 && ra==(uintptr_t)phy_rf_init+0x22 &&
               vendor_reg0_staged==0x00af006a && reg==1 && value==0x7f) {
                /*
                 * Batch both fixed stores with independent verification and
                 * inverse stores. Vendor timing and production calibration
                 * are outside this gate.
                 */
#ifdef S31_WORKER_MASTER_TERMINAL
		if (worker_command(S31_PHY_WORKER_BIAS_VENDOR, NULL) !=
		    S31_PHY_WORKER_MASTER_TERMINAL)
			_exit(100);
		_exit(101); /* Kernel marker owns the host reset decision. */
#else
#ifdef S31_WORKER_RF_PWR
                if(worker_command(S31_PHY_WORKER_BIAS_VENDOR,NULL)!=S31_PHY_WORKER_RF_PWR_READY)
                    _exit(100);
                static const char passed[]="S31_RF_PWR_PASS\n";
#else
                if(worker_command(S31_PHY_WORKER_BIAS_VENDOR,NULL))
                    _exit(100);
                static const char passed[]="S31_BIAS_VENDOR_PASS\n";
#endif
                rf_stage=6;
                (void)write(STDOUT_FILENO,passed,sizeof(passed)-1);
                uc->uc_mcontext.__gregs[0]=ra;
                return;
#endif
            }
        }
    }
    if(armed && rf_stage==6 && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       pc==(uintptr_t)phy_open_i2c_xpd_new+0xa &&
       (uintptr_t)si->si_addr==0x20704184 &&
       ra==(uintptr_t)phy_rf_init+0x2c && a0==1) {
#ifdef S31_WORKER_RF_PWR
        static const char passed[]="S31_REAL_ENTRY_RF_PWR_NEXT_PMU_PASS\n"
#else
        static const char passed[]="S31_REAL_ENTRY_VENDOR_BIAS_NEXT_PMU_PASS\n"
#endif
                                   "S31_REAL_ENTRY_RF_PREFIX_PASS\n";
        (void)write(STDOUT_FILENO,passed,sizeof(passed)-1);
        _exit(77);
    }
#endif
#endif
#endif
#endif
#else
    if(armed && fe_loaded && sig==SIGSEGV && si->si_code==SEGV_ACCERR &&
       (uintptr_t)si->si_addr==FE_FAULT && pc==fe+0x4a &&
       (uint32_t)uc->uc_mcontext.__gregs[14]==((fe_word & ~0xf00u)|0x800u)) {
        static const char marker[]="S31_REAL_ENTRY_BB_STORE_FE_LOAD_GUARD_PASS\n";
        (void)write(STDOUT_FILENO,marker,sizeof(marker)-1);
        _exit(77);
    }
#endif
#endif
#endif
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
 #ifdef S31_WORKER_WRITE
    if(!map(FE_PAGE,PROT_NONE)) return 18;
#ifdef S31_WORKER_FE_OFF
    if(!map(0x2f800000,PROT_NONE)) return 20;
#ifdef S31_WORKER_FREQ
    if(!map(0x2010f000,PROT_NONE)) return 21;
#endif
#endif
#endif
#ifdef S31_WORKER_BIAS_VENDOR
    if(!map(0x20704000,PROT_NONE)) return 24;
#endif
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
#ifdef S31_WORKER_FREQ
    if(sigaction(SIGILL,&sa,NULL))
        return 22;
#endif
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
#ifdef S31_WORKER_MEDIATED
    worker_fd=open("/dev/s31-phy-worker",O_RDONLY|O_CLOEXEC);
    if(worker_fd<0)
        return 9;
    uint32_t word;
    if(ioctl(worker_fd,S31_PHY_WORKER_READ_BB,&word)!=-1 || errno!=ESTALE)
        return 10;
    int sysfs=open("/sys/devices/esp32s31-wifi-irq-owner/hold_once",O_WRONLY|O_CLOEXEC);
    if(sysfs<0 || write(sysfs,"1",1)!=-1 || errno!=EBUSY || close(sysfs))
        return 17;
    int second=open("/dev/s31-phy-worker",O_RDONLY|O_CLOEXEC);
    if(second>=0 || errno!=EBUSY)
        return 11;
    if(ioctl(worker_fd,_IO(0xb7,0x7f))!=-1 || errno!=ENOTTY)
        return 12;
    pid_t other=fork();
    int status;
    if(other<0) return 13;
    if(!other) _exit(ioctl(worker_fd,S31_PHY_WORKER_START)==-1 && errno==EPERM ? 0 : 1);
    if(waitpid(other,&status,0)!=other || !WIFEXITED(status) || WEXITSTATUS(status))
        return 14;
    if(ioctl(worker_fd,S31_PHY_WORKER_START))
        return 15;
    if(ioctl(worker_fd,S31_PHY_WORKER_START)!=-1 || errno!=EALREADY)
        return 16;
#ifdef S31_WORKER_WRITE
    word=0;
    if(ioctl(worker_fd,S31_PHY_WORKER_CLEAR_BB,&word)!=-1 || errno!=EINVAL ||
       ioctl(worker_fd,S31_PHY_WORKER_READ_FE,&word)!=-1 || errno!=EINVAL)
        return 19;
#endif
#ifdef S31_WORKER_FREQ
    if(ioctl(worker_fd,S31_PHY_WORKER_FREQ_RESET)!=-1 || errno!=EINVAL ||
       ioctl(worker_fd,S31_PHY_WORKER_FREQ_DISABLE)!=-1 || errno!=EINVAL ||
       ioctl(worker_fd,S31_PHY_WORKER_ANA_IDLE)!=-1 || errno!=EINVAL)
        return 23;
#endif
    puts("S31_PHY_WORKER_NEGATIVE_PASS");
#endif
    alarm(5);
    armed=1;
    (void)register_chipv7_phy(&input,&cal.data,PHY_RF_CAL_FULL);
    armed=0;
    return 8; /* Return instead of expected trap is failure. */
}
#ifndef S31_WORKER_EXPIRY_WAIT
#define S31_WORKER_EXPIRY_WAIT 2
#endif

int main(void)
{
    _Static_assert(sizeof(esp_phy_init_data_t)==128,"init ABI");
    _Static_assert(sizeof(esp_phy_calibration_data_t)==1904,"cal ABI");
    setvbuf(stdout,NULL,_IONBF,0);
#ifdef S31_WORKER_MASTER_TERMINAL
	pid_t pid = fork();
	int status;

	if (pid < 0)
		return 1;
	if (!pid)
		_exit(child(0));
	return waitpid(pid, &status, 0) == pid && WIFEXITED(status) &&
	       WEXITSTATUS(status) == 101 ? 0 : 2;
#else
    for(unsigned i=0;i<2;i++){
        pid_t pid=fork();int status;
        if(pid<0) return 1;
        if(!pid) _exit(child(i));
        if(waitpid(pid,&status,0)!=pid||!WIFEXITED(status)||WEXITSTATUS(status)!=77)
            return 2;
#ifdef S31_WORKER_MEDIATED
        /* The kernel, not this exiting worker, owns the deadline. */
        sleep(S31_WORKER_EXPIRY_WAIT);
#endif
    }
#ifdef S31_WORKER_MEDIATED
    int fd=open("/dev/s31-phy-worker",O_RDONLY|O_CLOEXEC);
    uint32_t value;
    if(fd<0 || ioctl(fd,S31_PHY_WORKER_START))
        return 3;
    sleep(S31_WORKER_EXPIRY_WAIT);
    if(ioctl(fd,S31_PHY_WORKER_READ_BB,&value)!=-1 || errno!=ESTALE ||
       ioctl(fd,S31_PHY_WORKER_START)!=-1 || errno!=EALREADY || close(fd))
        return 4;
    puts("S31_PHY_WORKER_EXPIRY_PASS");
    puts("S31_REAL_ENTRY_MEDIATED_BOTH_HARTS_PASS");
#else
    puts("S31_REAL_ENTRY_GUARDED_BOTH_HARTS_PASS");
#endif
    puts("RF_EXECUTION_ALLOWED=false");
    return 0;
#endif
}
