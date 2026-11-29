/* SPDX-License-Identifier: Apache-2.0 */
/* Lab only: actual vendor initializer with private CPU-visible state.
 * No RF, callback invocation, physical SRAM writes, or peripheral mappings.
 */
#define _GNU_SOURCE
#include <fcntl.h>
#include <inttypes.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

#define ENTRY 0x2f801000u
#define BODY  0x2f824000u
#define STATE 0x2f07f000u
#define TABLE_OFF 0x944u
#define SLOTS_OFF 0xc3cu
#define PAGE 4096u

extern void phy_get_romfunc_addr(void);
extern unsigned char phy_param[492];
/* Address comparisons only; no callback ABI or invocation implied. */
extern unsigned char phy_get_i2c_read_mask_new[], phy_get_i2c_hostid_new[];
extern unsigned char phy_set_rx_comp_new[], phy_set_tsens_power[];
extern unsigned char phy_set_tsens_range[], phy_get_tsens_value[];
extern unsigned char phy_wifi_get_tx_tab_new[], phy_bt_get_tx_tab_new[];
extern unsigned char phy_txgain_comp_pacfg_new[];

/* Deliberate fatal guards, NOT working critical-section implementations. */
__attribute__((noreturn)) void phy_i2c_enter_critical(void) { abort(); }
__attribute__((noreturn)) void phy_i2c_exit_critical(void) { abort(); }

static const unsigned char entries[] = {0x6f,0x30,0x52,0x09,0x6f,0x30,0x72,0x08};
static const unsigned char bodies[] = {
    0xb7,0x07,0x08,0x2f,0x03,0xa5,0xc7,0xc3,0x82,0x80,
    0xb7,0x07,0x08,0x2f,0x23,0xa0,0xa7,0xc4,0x82,0x80
};
static const uint32_t table_baseline[13] = {
    0x2f829f18,0x2f829f1a,0x2f829f84,0x2f829fc0,0x2f8244fe,
    0x2f8278b0,0x2f825dc8,0x2f825ecc,0x2f825f7c,0x2f82711c,
    0x2f827392,0x2f8266da,0x2f8288de
};

static void *fixed(uint32_t addr, int prot, int flags, int fd, off_t off)
{
    void *want = (void *)(uintptr_t)addr;
    void *got = mmap(want, PAGE, prot, flags | MAP_FIXED_NOREPLACE, fd, off);
    if (got != want) {
        if (got != MAP_FAILED) munmap(got, PAGE);
        return NULL;
    }
    return got;
}

static int run(unsigned cpu, int fd)
{
    const struct { unsigned off; uintptr_t address; } patch[] = {
        {0, (uintptr_t)phy_i2c_enter_critical},
        {4, (uintptr_t)phy_i2c_exit_critical},
        {8, (uintptr_t)phy_get_i2c_read_mask_new},
        {12, (uintptr_t)phy_get_i2c_hostid_new},
        {20, (uintptr_t)phy_set_rx_comp_new},
        {24, (uintptr_t)phy_set_tsens_power},
        {28, (uintptr_t)phy_set_tsens_range},
        {32, (uintptr_t)phy_get_tsens_value},
        {36, (uintptr_t)phy_wifi_get_tx_tab_new},
        {40, (uintptr_t)phy_bt_get_tx_tab_new},
        {48, (uintptr_t)phy_txgain_comp_pacfg_new}
    };
    cpu_set_t set;
    unsigned char *p, *entry, *body;
    _Alignas(4) unsigned char expect[PAGE];
    unsigned char params[sizeof(phy_param)];
    uint32_t physical[32], slots[2], val;
    unsigned i;
    CPU_ZERO(&set); CPU_SET(cpu, &set);
    if (sched_setaffinity(0,sizeof(set),&set) || sched_getcpu() != (int)cpu) return 1;
    entry = fixed(ENTRY,PROT_READ|PROT_EXEC,MAP_SHARED,fd,ENTRY);
    body = fixed(BODY,PROT_READ|PROT_EXEC,MAP_SHARED,fd,BODY);
    if (!entry || !body || memcmp(entry+0x1f8,entries,sizeof(entries)) ||
        memcmp(body+0xa82,bodies,sizeof(bodies))) return 2;

    p = fixed(STATE,PROT_READ,MAP_SHARED,fd,STATE);
    if (!p) return 3;
    memcpy(physical,p+TABLE_OFF,sizeof(physical));
    memcpy(slots,p+SLOTS_OFF,sizeof(slots));
    if (memcmp(physical,table_baseline,sizeof(table_baseline)) ||
        slots[0] != STATE+TABLE_OFF || slots[1]) return 4;
    if (munmap(p,PAGE)) return 5;

    p = fixed(STATE,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if (!p) return 6;
    memset(p,0xa5,PAGE);
    memcpy(p+TABLE_OFF,physical,sizeof(physical));
    memcpy(p+SLOTS_OFF,slots,sizeof(slots));
    memcpy(expect,p,PAGE);
    memcpy(params,phy_param,sizeof(params));
    val=(uint32_t)(uintptr_t)phy_param;
    memcpy(expect+SLOTS_OFF+4,&val,4);
    for (i=0;i<sizeof(patch)/sizeof(patch[0]);i++) {
        val=(uint32_t)patch[i].address;
        if (!val || (val&1) || (val>=0x2f000000 && val<0x2f850000)) return 7;
        memcpy(expect+TABLE_OFF+patch[i].off,&val,4);
    }
    phy_get_romfunc_addr();
    if (memcmp(p,expect,PAGE) || memcmp(params,phy_param,sizeof(params))) {
        puts("PHY_INIT_SHADOW_MISMATCH");
        return 8;
    }
    printf("PHY_INIT_VENDOR_PASS cpu=%u param_bytes=%zu callbacks=%zu\n",
           cpu,sizeof(phy_param),sizeof(patch)/sizeof(patch[0]));
    /* Repeated initialization must make no additional change. */
    phy_get_romfunc_addr();
    if (memcmp(p,expect,PAGE) || memcmp(params,phy_param,sizeof(params))) return 9;
    if (munmap(p,PAGE)) return 10;
    p=fixed(STATE,PROT_READ,MAP_SHARED,fd,STATE);
    if (!p || memcmp(p+TABLE_OFF,physical,sizeof(physical)) ||
        memcmp(p+SLOTS_OFF,slots,sizeof(slots))) return 11;
    printf("PHY_INIT_PHYSICAL_UNCHANGED cpu=%u\n",cpu);
    if (munmap(p,PAGE)||munmap(entry,PAGE)||munmap(body,PAGE)) return 12;
    return sched_getcpu() != (int)cpu;
}

int main(void)
{
    unsigned cpu;
    int fd,status,failed=0;
    setvbuf(stdout,NULL,_IONBF,0);
    if (sysconf(_SC_PAGESIZE)!=PAGE) return 1;
    fd=open("/dev/mem",O_RDONLY|O_CLOEXEC);
    if(fd<0) return 2;
    for(cpu=0;cpu<2;cpu++){
        pid_t child=fork();
        if(child<0) return 3;
        if(!child){alarm(5);_exit(run(cpu,fd));}
        if(waitpid(child,&status,0)!=child) return 4;
        if(!WIFEXITED(status)||WEXITSTATUS(status)){
            printf("PHY_INIT_CHILD_FAIL cpu=%u status=%d\n",cpu,status);
            failed=1;
        }
    }
    close(fd);
    if(failed)return 5;
    puts("S31_PHY_VENDOR_INITIALIZER_SHADOW_PASS");
    return 0;
}
