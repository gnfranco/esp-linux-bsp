/* SPDX-License-Identifier: Apache-2.0 */
/* Fixed, read-only ROM snapshots. Never execute captured instructions. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

#define ROM_START UINT32_C(0x2f800000)
#define ROM_END   UINT32_C(0x2f850000)
#define PAGE      4096u

static int word(int fd, uint32_t addr, uint32_t *value)
{
    volatile const uint32_t *p;
    uint32_t first, second;
    if ((addr & 3) || addr < ROM_START || addr > ROM_END - 4)
        return 1;
    void *m = mmap(NULL, PAGE, PROT_READ, MAP_SHARED, fd, addr & ~(PAGE-1));
    if (m == MAP_FAILED)
        return 1;
    p = m;
    first = p[(addr & (PAGE-1))/4];
    second = p[(addr & (PAGE-1))/4];
    if (munmap(m, PAGE) || first != second)
        return 1;
    *value = first;
    return 0;
}

static int entry(int fd, const char *name, uint32_t addr)
{
    uint32_t w, imm, target, base;
    if (word(fd, addr, &w) || (w & 0xfff) != 0x06f)
        return 1; /* require JAL x0 */
    imm = ((w >> 31) << 20) | (((w >> 12) & 255) << 12) |
          (((w >> 20) & 1) << 11) | (((w >> 21) & 1023) << 1);
    if (imm & (1u << 20))
        imm |= 0xffe00000u;
    target = addr + imm;
    base = target & ~3u;
    if (target < ROM_START || base > ROM_END - 256)
        return 1;
    printf("ROM_ENTRY %s %08" PRIx32 " %08" PRIx32 " %08" PRIx32 "\n",
           name, addr, w, target);
    for (unsigned i=0; i<64; i++) {
        if (word(fd, base + i*4, &w))
            return 1;
        printf("ROM_WORD %s %08" PRIx32 " %08" PRIx32 "\n",
               name, base+i*4, w);
    }
    return 0;
}

int main(void)
{
    int fd, status;
    pid_t pid;
    setvbuf(stdout, NULL, _IONBF, 0);
    fd = open("/dev/mem", O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return 1;
    pid = fork();
    if (pid < 0) { close(fd); return 1; }
    if (!pid) {
        uint32_t chip, eco;
        alarm(10);
        if (word(fd, ROM_START+0x10, &chip) || word(fd, ROM_START+0x14, &eco) ||
            chip != 0x20 || eco != 0)
            _exit(2);
        if (entry(fd, "dis_freq", 0x2f8012ac) ||
            entry(fd, "wait_freq", 0x2f8012b0) ||
            entry(fd, "force_txrx_off", 0x2f8013ec) ||
            entry(fd, "i2c_master_reset", 0x2f80122c))
            _exit(3);
        _exit(0);
    }
    close(fd);
    if (waitpid(pid, &status, 0) != pid ||
        !WIFEXITED(status) || WEXITSTATUS(status))
        return 4;
    puts("S31_ROM_SHUTDOWN_READ_PASS");
    return 0;
}
