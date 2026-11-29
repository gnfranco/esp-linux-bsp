/* SPDX-License-Identifier: Apache-2.0 */
/* Fixed read-only silicon observation; no ROM execution or writes. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

static int inspect(int fd, off_t base, unsigned int first, unsigned int count)
{
	volatile const uint32_t *p;
	void *map = mmap(NULL, 4096, PROT_READ, MAP_SHARED, fd, base);
	unsigned int i;
	if (map == MAP_FAILED) {
		perror("ROM mmap");
		return 1;
	}
	p = map;
	for (i = 0; i < count; i++) {
		uint32_t a = p[first / 4 + i], b = p[first / 4 + i];
		if (a != b) {
			fprintf(stderr, "unstable sample\n");
			return 2;
		}
		printf("ROM_WORD %08" PRIx32 " %08" PRIx32 "\n",
		       (uint32_t)base + first + i * 4, a);
	}
	return munmap(map, 4096) != 0;
}
int main(void)
{
	int fd, status;
	pid_t child;
	setvbuf(stdout, NULL, _IONBF, 0);
	fd = open("/dev/mem", O_RDONLY | O_CLOEXEC);
	if (fd < 0) { perror("open"); return 1; }
	child = fork();
	if (child < 0) { perror("fork"); return 1; }
	if (!child) {
		alarm(5);
		if (inspect(fd, 0x2f800000, 0x10, 2) ||
		    inspect(fd, 0x2f801000, 0x1f8, 2) ||
		    inspect(fd, 0x2f824000, 0xa80, 32) ||
		    inspect(fd, 0x2f07f000, 0xc3c, 2) ||
		    inspect(fd, 0x2f07f000, 0x944, 32))
			_exit(2);
		_exit(0);
	}
	close(fd);
	if (waitpid(child, &status, 0) != child) return 1;
	if (WIFSIGNALED(status)) {
		printf("ROM_READ_CHILD_SIGNAL=%d\n", WTERMSIG(status));
		return 3;
	}
	if (!WIFEXITED(status) || WEXITSTATUS(status)) return 4;
	puts("S31_ROM_USER_READ_COMPLETE");
	return 0;
}
