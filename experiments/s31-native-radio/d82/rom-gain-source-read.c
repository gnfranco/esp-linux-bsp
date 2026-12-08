/* SPDX-License-Identifier: Apache-2.0 */
/* Inspect only the D81-verified S31 mask-ROM direct callee, never execute a ROM routine or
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
static int read_callee(int fd)
{
    const uint32_t caller = UINT32_C(0x2f823f10);
    const uint32_t expected = UINT32_C(0x2f8278d8);
    uint32_t chip, eco, raw;
    if (word(fd, LO+0x10, &chip) || word(fd, LO+0x14, &eco) ||
        chip != 0x20 || eco != 0)
        return 1;
    printf("D82_ROM_CHIP %08" PRIx32 " ECO %08" PRIx32 "\n", chip, eco);
    if (word(fd, caller, &raw) || raw != UINT32_C(0x1c9030ef) ||
        (raw & 0xfff) != 0x0ef)
        return 2;
    uint32_t imm = ((raw>>31)<<20)|(((raw>>12)&255)<<12)|
        (((raw>>20)&1)<<11)|(((raw>>21)&1023)<<1);
    int32_t offset = (int32_t)(imm<<11)>>11;
    uint32_t target = caller + offset;
    if (target != expected || (target & 3) || target < LO || target > HI-512)
        return 3;
    printf("D82_ROM_CALL %08" PRIx32 " %08" PRIx32 "\n", caller, raw);
    printf("D82_ROM_TARGET %08" PRIx32 "\n", target);
    for (unsigned j = 0; j < 128; j++) {
        uint32_t val;
        if (word(fd, target+j*4, &val))
            return 4;
        printf("D82_ROM_WORD %08" PRIx32 " %08" PRIx32 "\n", target+j*4, val);
    }
    puts("D82_ROM_READ_COMPLETE");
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
    if(!pid){alarm(10);_exit(read_callee(fd));}
    close(fd);
    if(waitpid(pid,&status,0)!=pid||!WIFEXITED(status)) return 5;
    return WEXITSTATUS(status);
}
