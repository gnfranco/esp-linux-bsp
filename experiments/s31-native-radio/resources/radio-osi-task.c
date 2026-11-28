/* SPDX-License-Identifier: Apache-2.0 */
#define _GNU_SOURCE
#include "radio-osi-task.h"
#include <pthread.h>
#include <sched.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>

_Static_assert(ESP_WIFI_OS_ADAPTER_VERSION == 9, "OSI v9 required");
typedef void (*entry_fn)(void *);
_Static_assert(sizeof(entry_fn) == sizeof(void *), "unsupported function pointer ABI");
enum state { EMPTY, STARTING, RUNNING, EXITING, REAPING };
static pthread_mutex_t guard = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static pthread_t controller, worker;
static enum state state;
static uintptr_t generation = 1, token;
static _Thread_local uintptr_t current;
static int32_t priorities;
static int cpus[2];
static int startup_error;
static bool startup_ready, released;
static int target_cpu;
static entry_fn entry;
static void *argument;

static void check(int rc) { if (rc) abort(); }
static void lock(void) { check(pthread_mutex_lock(&guard)); }
static void unlock(void) { check(pthread_mutex_unlock(&guard)); }
static void wake(void) { check(pthread_cond_broadcast(&cv)); }
static void wait(void) { check(pthread_cond_wait(&cv, &guard)); }
static bool control(void) { return pthread_equal(pthread_self(), controller); }
static void mark_exiting(void *unused)
{
    (void)unused;
    lock();
    if (state != RUNNING) abort();
    state = EXITING;
    wake();
    unlock();
}
static void *run(void *unused)
{
    (void)unused;
    check(pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL));
    int err = 0;
    if (target_cpu >= 0) {
        cpu_set_t set;
        CPU_ZERO(&set);
        CPU_SET(target_cpu, &set);
        err = pthread_setaffinity_np(pthread_self(), sizeof(set), &set);
    }
    lock();
    current = token;
    startup_error = err;
    startup_ready = true;
    wake();
    while (!released) wait();
    entry_fn fn = entry;
    void *arg = argument;
    unlock();
    if (err) return NULL;
    pthread_cleanup_push(mark_exiting, NULL);
    fn(arg);
    pthread_cleanup_pop(1);
    return NULL;
}
static void reap_locked(void)
{
    pthread_t t = worker;
    state = REAPING;
    unlock();
    check(pthread_join(t, NULL));
    lock();
    state = EMPTY;
    token = 0;
    entry = NULL;
    argument = NULL;
}
bool radio_osi_task_quiescent(void)
{
    if (!priorities || !control()) return false;
    lock();
    if (state == EXITING) reap_locked();
    bool empty = state == EMPTY;
    unlock();
    return empty;
}
static int32_t create_pinned(void *fnptr, const char *name, uint32_t stack_bytes,
                             void *arg, uint32_t prio, void *out, uint32_t core)
{
    (void)name; /* Diagnostic name not implemented. */
    if (!control() || !fnptr || !stack_bytes || stack_bytes > 1048576u ||
        prio >= (uint32_t)priorities) return -1;
    lock();
    if (state != EMPTY || generation == UINTPTR_MAX) {
        unlock();
        return -1;
    }
    size_t size = stack_bytes;
    if (size < (size_t)PTHREAD_STACK_MIN) size = (size_t)PTHREAD_STACK_MIN;
    size = (size + 4095u) & ~(size_t)4095u;
    pthread_attr_t attr;
    check(pthread_attr_init(&attr));
    int err = pthread_attr_setstacksize(&attr, size);
    if (err) { check(pthread_attr_destroy(&attr)); unlock(); return -1; }
    token = ++generation;
    memcpy(&entry, &fnptr, sizeof(entry));
    argument = arg;
    target_cpu = core < 2 ? cpus[core] : -1;
    startup_ready = released = false;
    state = STARTING;
    err = pthread_create(&worker, &attr, run, NULL);
    check(pthread_attr_destroy(&attr));
    if (err) {
        state = EMPTY; token = 0; entry = NULL; argument = NULL;
        unlock(); return -1;
    }
    while (!startup_ready) wait();
    if (startup_error) {
        released = true; wake();
        reap_locked(); unlock(); return -1;
    }
    state = RUNNING;
    if (out) {
        void *handle = (void *)token;
        memcpy(out, &handle, sizeof(handle));
    }
    released = true;
    wake();
    unlock();
    return 1;
}
static int32_t create(void *fn, const char *name, uint32_t bytes, void *arg,
                      uint32_t prio, void *out)
{
    return create_pinned(fn, name, bytes, arg, prio, out, UINT32_MAX);
}
static void *get_current(void)
{
    if (current) return (void *)current;
    if (control()) return (void *)(uintptr_t)1;
    abort();
}
static int32_t get_max(void) { return priorities; }
static void delete_task(void *handle)
{
    uintptr_t t = (uintptr_t)handle;
    if (current && (!t || t == current)) pthread_exit(NULL);
    if (!control() || !t) abort();
    lock();
    /* Live remote deletion MUST NOT return and permit queue free. */
    if (state != EXITING || t != token) abort();
    reap_locked();
    unlock();
}
bool radio_osi_task_wire(wifi_osi_funcs_t *osi, int32_t max_priorities,
                         int cpu0, int cpu1)
{
    if (!osi || osi->_version != ESP_WIFI_OS_ADAPTER_VERSION ||
        priorities || max_priorities < 3 ||
        cpu0 < 0 || cpu0 >= CPU_SETSIZE ||
        cpu1 < 0 || cpu1 >= CPU_SETSIZE || cpu0 == cpu1) return false;
    controller = pthread_self();
    cpus[0] = cpu0; cpus[1] = cpu1;
    priorities = max_priorities;
    osi->_task_create = create;
    osi->_task_create_pinned_to_core = create_pinned;
    osi->_task_delete = delete_task;
    osi->_task_get_current_task = get_current;
    osi->_task_get_max_priority = get_max;
    return true;
}
