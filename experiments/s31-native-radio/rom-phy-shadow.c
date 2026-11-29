/* SPDX-License-Identifier: Apache-2.0 */
/* Lab only: fixed ROM leaves; setter is exercised on anonymous RAM only. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <inttypes.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

#define ENTRY_PHYS 0x2f801000u
#define BODY_PHYS 0x2f824000u
#define DELTA (BODY_PHYS - ENTRY_PHYS)
#define SPAN (DELTA + 4096u)
#define STATE_PHYS 0x2f07f000u

static const unsigned char entries[] = {0x6f,0x30,0x52,0x09,0x6f,0x30,0x72,0x08};
static const unsigned char bodies[] = {
	0xb7,0x07,0x08,0x2f,0x03,0xa5,0xc7,0xc3,0x82,0x80,
	0xb7,0x07,0x08,0x2f,0x23,0xa0,0xa7,0xc4,0x82,0x80
};

static int run(unsigned cpu, int fd)
{
	cpu_set_t set;
	unsigned char *base;
	void *p, *state = (void *)(uintptr_t)STATE_PHYS;
	volatile uint32_t *slots;
	void *(*get)(void);
	void (*setparam)(void *);
	_Alignas(16) unsigned char param[492] = {0};
	unsigned i;

	CPU_ZERO(&set);
	CPU_SET(cpu, &set);
	if (sched_setaffinity(0, sizeof(set), &set) || sched_getcpu() != (int)cpu)
		return 1;
	base = mmap(NULL, SPAN, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
	if (base == MAP_FAILED) return 2;
	p = mmap(base, 4096, PROT_READ | PROT_EXEC, MAP_FIXED | MAP_SHARED, fd, ENTRY_PHYS);
	if (p != base) return 3;
	p = mmap(base + DELTA, 4096, PROT_READ | PROT_EXEC, MAP_FIXED | MAP_SHARED, fd, BODY_PHYS);
	if (p != base + DELTA) return 4;
	if (memcmp(base + 0x1f8, entries, sizeof(entries)) ||
	    memcmp(base + DELTA + 0xa82, bodies, sizeof(bodies)))
		return 5;

	/* MAP_FIXED_NOREPLACE must return the exact requested address. */
	p = mmap(state, 4096, PROT_READ, MAP_FIXED_NOREPLACE | MAP_SHARED, fd, STATE_PHYS);
	if (p != state) { perror("physical state RO"); return 6; }
	slots = (volatile uint32_t *)((unsigned char *)p + 0xc3c);
	if (slots[0] != 0x2f07f944 || slots[1] != 0) return 7;
	get = (void *(*)(void))(base + 0x1fc);
	setparam = (void (*)(void *))(base + 0x1f8);
	for (i = 0; i < 4; i++) {
		if ((uintptr_t)get() != slots[0] || slots[1] || sched_getcpu() != (int)cpu)
			return 8;
	}
	printf("PHY_ROM_GETTER_PASS cpu=%u ptr=%08" PRIx32 " calls=4\n", cpu, slots[0]);
	if (munmap(p, 4096)) return 9;

	/* No physical memory backing here. Do not execute setter on real SRAM. */
	p = mmap(state, 4096, PROT_READ | PROT_WRITE,
		 MAP_FIXED_NOREPLACE | MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
	if (p != state) { perror("private state RW"); return 10; }
	slots = (volatile uint32_t *)((unsigned char *)p + 0xc3c);
	slots[0] = 0x12345678;
	slots[2] = 0x87654321;
	if ((uintptr_t)get() != slots[0]) return 11;
	setparam(param);
	if (slots[1] != (uintptr_t)param || slots[0] != 0x12345678 || slots[2] != 0x87654321)
		return 12;
	setparam(NULL);
	if (slots[1] || slots[0] != 0x12345678 || slots[2] != 0x87654321)
		return 13;
	printf("PHY_ROM_SETTER_SHADOW_PASS cpu=%u bytes=492\n", cpu);
	if (munmap(p, 4096)) return 14;

	p = mmap(state, 4096, PROT_READ, MAP_FIXED_NOREPLACE | MAP_SHARED, fd, STATE_PHYS);
	if (p != state) return 15;
	slots = (volatile uint32_t *)((unsigned char *)p + 0xc3c);
	if (slots[0] != 0x2f07f944 || slots[1] || (uintptr_t)get() != slots[0])
		return 16;
	printf("PHY_ROM_PHYSICAL_STATE_UNCHANGED cpu=%u\n", cpu);
	if (munmap(p, 4096) || munmap(base, SPAN)) return 17;
	return 0;
}

int main(void)
{
	int fd, status, failed = 0;
	unsigned cpu;
	setvbuf(stdout, NULL, _IONBF, 0);
	if (sysconf(_SC_PAGESIZE) != 4096) return 1;
	fd = open("/dev/mem", O_RDONLY | O_CLOEXEC);
	if (fd < 0) { perror("open"); return 1; }
	for (cpu = 0; cpu < 2; cpu++) {
		pid_t child = fork();
		if (child < 0) return 2;
		if (!child) { alarm(5); _exit(run(cpu, fd)); }
		if (waitpid(child, &status, 0) != child) return 3;
		if (!WIFEXITED(status) || WEXITSTATUS(status)) {
			printf("PHY_ROM_CHILD_FAIL cpu=%u status=%d\n", cpu, status);
			failed = 1;
		}
	}
	close(fd);
	if (failed) return 4;
	puts("S31_PHY_ROM_GETTER_SHADOW_PASS");
	return 0;
}
