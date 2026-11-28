/* SPDX-License-Identifier: Apache-2.0 */
#define _GNU_SOURCE
#include "radio-osi-task.h"
#include <assert.h>
#include <stdatomic.h>
#include <sched.h>
#include <signal.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
static wifi_osi_funcs_t w = { ._version = ESP_WIFI_OS_ADAPTER_VERSION };
static atomic_int mode, entered, go;
static void *handle;
static int expect_cpu = -1;
static void worker(void *arg)
{
    assert(arg == &w);
    assert(w._task_get_current_task() == handle);
    if (expect_cpu >= 0) assert(sched_getcpu() == expect_cpu);
    atomic_store(&entered, 1);
    while (!atomic_load(&go)) sched_yield();
    if (atomic_load(&mode)) { w._task_delete(NULL); abort(); }
}
static void *fnptr(void)
{
    void (*f)(void *) = worker;
    void *p;
    memcpy(&p, &f, sizeof(p));
    return p;
}
static void wait_entered(void)
{
    for (int i = 0; i < 5000; ++i) {
        if (atomic_load(&entered)) return;
        struct timespec ts = {.tv_nsec = 1000000};
        nanosleep(&ts, NULL);
    }
    assert(!"startup timeout");
}
static void finish(void)
{
    atomic_store(&go, 1);
    for (int i = 0; i < 5000; ++i) {
        if (radio_osi_task_quiescent()) return;
        struct timespec ts = {.tv_nsec = 1000000};
        nanosleep(&ts, NULL);
    }
    assert(!"exit timeout");
}
static void reset(void)
{
    atomic_store(&entered, 0);
    atomic_store(&go, 0);
    handle = NULL;
}
int main(void)
{
    cpu_set_t set;
    assert(sched_getaffinity(0, sizeof(set), &set) == 0);
    int cpu = -1, other = -1;
    for (int i = 0; i < CPU_SETSIZE; ++i) if (CPU_ISSET(i, &set)) {
        if (cpu < 0) cpu = i; else {other = i; break;}
    }
    assert(cpu >= 0);
    if (other < 0) other = (cpu + 1) % CPU_SETSIZE;
    assert(!radio_osi_task_wire(NULL, 25, cpu, other));
    assert(radio_osi_task_wire(&w, 25, cpu, other));
    assert(!radio_osi_task_wire(&w, 25, cpu, other));
    assert(w._task_get_max_priority() == 25);
    assert(w._task_get_current_task() != NULL);
    assert(radio_osi_task_quiescent());
    assert(w._task_create(fnptr(), "bad", 0, &w, 23, &handle) != 1);
    assert(w._task_create(fnptr(), "bad", 65536, &w, 25, &handle) != 1);
    expect_cpu = cpu;
    assert(w._task_create_pinned_to_core(fnptr(), "first", 65536, &w, 23, &handle, 0) == 1);
    wait_entered();
    assert(handle && handle != w._task_get_current_task());
    assert(!radio_osi_task_quiescent());
    assert(w._task_create(fnptr(), "busy", 65536, &w, 23, NULL) != 1);
    void *old = handle;
    finish();
    reset(); expect_cpu = -1; atomic_store(&mode, 1);
    assert(w._task_create(fnptr(), "self", 65536, &w, 23, &handle) == 1);
    wait_entered(); assert(handle != old); finish();
    /* Negative test in child, before it has any threads. */
    pid_t pid = fork();
    assert(pid >= 0);
    if (!pid) {
        reset();
        assert(w._task_create(fnptr(), "live", 65536, &w, 23, &handle) == 1);
        wait_entered();
        w._task_delete(handle);
        _exit(99);
    }
    int st;
    assert(waitpid(pid, &st, 0) == pid);
    assert(WIFSIGNALED(st) && WTERMSIG(st) == SIGABRT);
    puts("S31_WIFI_TASK_SINGLE_WORKER_HOST_PASS");
}
