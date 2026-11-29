/* SPDX-License-Identifier: Apache-2.0 */
/* Laboratory only: two fixed RX ROM pages, exact audited leaf body. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

#define ENTRY_PHYS 0x2f800000u
#define BODY_PHYS  0x2f821000u
#define BODY_DELTA (BODY_PHYS - ENTRY_PHYS)
#define SPAN (BODY_DELTA + 4096u)

static const unsigned char expected_entry[] = {0x6f,0x10,0x82,0x50};
static const unsigned char expected_body[] = {
	0x93,0x57,0xf5,0x41,0x3d,0x8d,0x1d,0x8d,0x82,0x80
};

static int run(unsigned int cpu, int fd)
{
	static const int input[] = {0, 1, -1, 17, -17, INT_MAX, -INT_MAX};
	unsigned char *base;
	void *p;
	cpu_set_t set;
	unsigned int i;
	int (*fn)(int);

	CPU_ZERO(&set);
	CPU_SET(cpu, &set);
	if (sched_setaffinity(0, sizeof(set), &set) || sched_getcpu() != (int)cpu) {
		perror("affinity");
		return 1;
	}
	base = mmap(NULL, SPAN, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
	if (base == MAP_FAILED) {
		perror("reserve");
		return 2;
	}
	p = mmap(base, 4096, PROT_READ | PROT_EXEC,
		 MAP_FIXED | MAP_SHARED, fd, ENTRY_PHYS);
	if (p != base) {
		perror("entry RX");
		return 3;
	}
	p = mmap(base + BODY_DELTA, 4096, PROT_READ | PROT_EXEC,
		 MAP_FIXED | MAP_SHARED, fd, BODY_PHYS);
	if (p != base + BODY_DELTA) {
		perror("body RX");
		return 4;
	}
	/* Validate the exact instruction bytes immediately before execution. */
	if (memcmp(base + 0x584, expected_entry, sizeof(expected_entry)) ||
	    memcmp(base + BODY_DELTA + 0xa8c, expected_body, sizeof(expected_body))) {
		puts("ROM_BYTES_MISMATCH");
		return 5;
	}
	printf("ROM_RX_BYTES_PASS cpu=%u\n", cpu);
	fn = (int (*)(int))(base + 0x584);
	for (i = 0; i < sizeof(input)/sizeof(input[0]); i++) {
		int expected = input[i] < 0 ? -input[i] : input[i];
		int got = fn(input[i]);
		if (got != expected || sched_getcpu() != (int)cpu) {
			printf("ROM_ABS_MISMATCH cpu=%u input=%d got=%d\n", cpu, input[i], got);
			return 6;
		}
		printf("ROM_ABS_PASS cpu=%u input=%d result=%d\n", cpu, input[i], got);
	}
	if (munmap(base, SPAN)) return 7;
	return 0;
}

int main(void)
{
	int fd, status, failed = 0;
	unsigned int cpu;
	setvbuf(stdout, NULL, _IONBF, 0);
	if (sysconf(_SC_PAGESIZE) != 4096) return 1;
	fd = open("/dev/mem", O_RDONLY | O_CLOEXEC);
	if (fd < 0) { perror("open"); return 1; }
	for (cpu = 0; cpu < 2; cpu++) {
		pid_t child = fork();
		if (child < 0) { perror("fork"); return 2; }
		if (!child) {
			alarm(5);
			_exit(run(cpu, fd));
		}
		if (waitpid(child, &status, 0) != child) return 3;
		if (WIFSIGNALED(status)) {
			printf("ROM_EXEC_CHILD_SIGNAL cpu=%u signal=%d\n", cpu, WTERMSIG(status));
			failed = 1;
		} else if (!WIFEXITED(status) || WEXITSTATUS(status)) {
			printf("ROM_EXEC_CHILD_RC cpu=%u status=%d\n", cpu, status);
			failed = 1;
		}
	}
	close(fd);
	if (failed) return 4;
	puts("S31_ROM_ABS_BOTH_HARTS_PASS");
	return 0;
}
