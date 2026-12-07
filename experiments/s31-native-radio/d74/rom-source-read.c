/* SPDX-License-Identifier: Apache-2.0 */
/* Inspect only named S31 mask-ROM entries, never execute a ROM routine or
 * access its data/peripheral addresses. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#define LO UINT32_C(0x2f800000)
#define HI UINT32_C(0x2f850000)
static int word(int fd, uint32_t addr, uint32_t *out)
{
    if ((addr & 3) || addr < LO || addr > HI - 4)
        return 1;
    volatile const uint32_t *p = mmap(0, 4096, PROT_READ, MAP_SHARED, fd, addr & ~4095U);
    if ((const void *)p == MAP_FAILED)
        return 1;
    uint32_t a = p[(addr & 4095) / 4], b = p[(addr & 4095) / 4];
    if (munmap((void *)p,4096) || a != b) return 1;
    *out = a;
    return 0;
}
static int read_entries(int fd)
{
    static const uint32_t entry[] = {0x2f801414,0x2f8015b8,0x2f8015bc,0x2f8015c8,0x2f8015d4,0x2f8015d8,0x2f801658};
    uint32_t chip, eco;
    if (word(fd,LO+0x10,&chip)||word(fd,LO+0x14,&eco)||chip!=0x20||eco!=0) return 1;
    printf("D74_ROM_CHIP %08" PRIx32 " ECO %08" PRIx32 "\n",chip,eco);
    for (unsigned i=0;i<sizeof(entry)/sizeof(entry[0]);i++) {
        uint32_t raw;
        if(word(fd,entry[i],&raw)) return 1;
        printf("D74_ROM_ENTRY %08" PRIx32 " %08" PRIx32 "\n",entry[i],raw);
        /* Only direct JAL x0 dispatch comes from the previously audited table.
         * Stop on any unexpected encoding; never follow indirect targets. */
        if ((raw & 0xfff)!=0x06f) return 2;
        uint32_t imm=((raw>>31)<<20)|(((raw>>12)&255)<<12)|(((raw>>20)&1)<<11)|(((raw>>21)&1023)<<1);
        int32_t offset=(int32_t)(imm<<11)>>11;
        uint32_t target=entry[i]+offset, start=target&~3U;
        if(start<LO||start>HI-132) return 3;
        printf("D74_ROM_TARGET %08" PRIx32 " %08" PRIx32 "\n",entry[i],target);
        for(unsigned j=0;j<33;j++){
            uint32_t val;
            if(word(fd,start+j*4,&val)) return 4;
            printf("D74_ROM_WORD %08" PRIx32 " %08" PRIx32 " %08" PRIx32 "\n",entry[i],start+j*4,val);
        }
    }
    puts("D74_ROM_READ_COMPLETE");
    return 0;
}
int main(void)
{
    int fd,status;
    setvbuf(stdout,0,_IONBF,0);
    fd=open("/dev/mem",O_RDONLY|O_CLOEXEC);
    if(fd<0) return 1;
    pid_t pid=fork();
    if(pid<0) return 1;
    if(!pid){alarm(10);_exit(read_entries(fd));}
    close(fd);
    if(waitpid(pid,&status,0)!=pid||!WIFEXITED(status)) return 5;
    return WEXITSTATUS(status);
}
