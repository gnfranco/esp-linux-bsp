/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L

#include "radio-osi-event.h"
#include "wifi_os_adapter.h"

#include <errno.h>
#include <pthread.h>
#include <stdlib.h>
#include <time.h>

struct waiter {
    struct waiter *next;
    uint32_t mask;
    uint32_t snapshot;
    bool all;
    bool clear;
    bool ready;
};

struct group {
    uintptr_t generation;
    uint32_t bits;
    struct waiter *waiters;
    unsigned count;
    bool live;
};

static struct group groups[RADIO_OSI_EVENT_MAX_GROUPS];
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed;
static uint32_t tick_duration_ns;
static radio_osi_event_fault_fn report_fault;

static void fault(enum radio_osi_event_fault reason)
{
    if (!report_fault) {
        abort();
    }
    report_fault(reason);
}

static struct group *lookup(void *event)
{
    uintptr_t token = (uintptr_t)event;
    uintptr_t slot = token % RADIO_OSI_EVENT_MAX_GROUPS;
    uintptr_t generation = token / RADIO_OSI_EVENT_MAX_GROUPS;
    struct group *group = &groups[slot];

    return group->live && group->generation == generation ? group : NULL;
}

static void *event_create(void)
{
    pthread_mutex_lock(&lock);
    for (unsigned i = 0; i < RADIO_OSI_EVENT_MAX_GROUPS; ++i) {
        struct group *group = &groups[i];
        /* Retire the slot at the last generation so stale tokens stay stale. */
        if (group->live ||
            group->generation == UINTPTR_MAX / RADIO_OSI_EVENT_MAX_GROUPS) {
            continue;
        }
        ++group->generation;
        group->bits = 0;
        group->live = true;
        uintptr_t token = group->generation * RADIO_OSI_EVENT_MAX_GROUPS + i;
        pthread_mutex_unlock(&lock);
        return (void *)token;
    }
    pthread_mutex_unlock(&lock);
    fault(RADIO_OSI_EVENT_CAPACITY);
    return NULL;
}

static void event_delete(void *event)
{
    pthread_mutex_lock(&lock);
    struct group *group = lookup(event);
    if (!group || group->count) {
        pthread_mutex_unlock(&lock);
        fault(group ? RADIO_OSI_EVENT_BUSY : RADIO_OSI_EVENT_INVALID_HANDLE);
        return;
    }
    group->live = false;
    pthread_mutex_unlock(&lock);
}

/* On success the caller owns the lock. */
static struct group *lock_group(void *event, uint32_t bits)
{
    if (bits & ~RADIO_OSI_EVENT_BITS) {
        fault(RADIO_OSI_EVENT_INVALID_BITS);
        return NULL;
    }
    pthread_mutex_lock(&lock);
    struct group *group = lookup(event);
    if (!group) {
        pthread_mutex_unlock(&lock);
        fault(RADIO_OSI_EVENT_INVALID_HANDLE);
    }
    return group;
}

static bool matches(uint32_t bits, uint32_t mask, bool all)
{
    return all ? (bits & mask) == mask : (bits & mask) != 0;
}

static uint32_t event_set(void *event, uint32_t bits)
{
    struct group *group = lock_group(event, bits);
    if (!group) {
        return 0;
    }
    uint32_t snapshot = group->bits | bits;
    uint32_t clear = 0;
    bool wake = false;

    for (struct waiter *waiter = group->waiters; waiter; waiter = waiter->next) {
        if (!waiter->ready && matches(snapshot, waiter->mask, waiter->all)) {
            waiter->snapshot = snapshot;
            waiter->ready = true;
            if (waiter->clear) {
                clear |= waiter->mask;
            }
            wake = true;
        }
    }
    uint32_t remaining = snapshot & ~clear;
    group->bits = remaining;
    if (wake) {
        pthread_cond_broadcast(&changed);
    }
    pthread_mutex_unlock(&lock);
    return remaining;
}

static uint32_t event_clear(void *event, uint32_t bits)
{
    struct group *group = lock_group(event, bits);
    if (!group) {
        return 0;
    }
    uint32_t previous = group->bits;
    group->bits &= ~bits;
    pthread_mutex_unlock(&lock);
    return previous;
}

static bool make_deadline(uint32_t ticks, struct timespec *deadline)
{
    const uint64_t ns_per_second = UINT64_C(1000000000);
    if (clock_gettime(CLOCK_MONOTONIC, deadline) != 0) {
        return false;
    }
    uint64_t ns = (uint64_t)ticks * tick_duration_ns + deadline->tv_nsec;
    uint64_t add = ns / ns_per_second;
    if (deadline->tv_sec < 0 || (uint64_t)deadline->tv_sec > UINT64_MAX - add)
        return false;
    uint64_t seconds = (uint64_t)deadline->tv_sec + add;
    deadline->tv_sec = (time_t)seconds;
    deadline->tv_nsec = (long)(ns % ns_per_second);
    return deadline->tv_sec >= 0 && (uint64_t)deadline->tv_sec == seconds;
}

static uint32_t event_wait(void *event, uint32_t mask, int clear, int all,
                           uint32_t ticks)
{
    if (!mask) {
        fault(RADIO_OSI_EVENT_INVALID_BITS);
        return 0;
    }
    struct group *group = lock_group(event, mask);
    if (!group) {
        return 0;
    }
    uint32_t result = group->bits;
    bool matched = matches(result, mask, all);
    if (matched || !ticks) {
        if (matched && clear) {
            group->bits &= ~mask;
        }
        pthread_mutex_unlock(&lock);
        return result;
    }

    if (group->count == RADIO_OSI_EVENT_MAX_WAITERS) {
        pthread_mutex_unlock(&lock);
        fault(RADIO_OSI_EVENT_CAPACITY);
        return 0;
    }
    struct timespec deadline;
    if (ticks != UINT32_MAX && !make_deadline(ticks, &deadline)) {
        pthread_mutex_unlock(&lock);
        fault(RADIO_OSI_EVENT_CLOCK_ERROR);
        return 0;
    }

    struct waiter waiter = {
        .next = group->waiters,
        .mask = mask,
        .all = all,
        .clear = clear,
    };
    group->waiters = &waiter;
    ++group->count;

    int error = 0;
    while (!waiter.ready && !error) {
        error = ticks == UINT32_MAX
            ? pthread_cond_wait(&changed, &lock)
            : pthread_cond_timedwait(&changed, &lock, &deadline);
    }

    /* A set committed before we reacquired the lock wins a timeout race. */
    result = waiter.ready ? waiter.snapshot : group->bits;
    struct waiter **link = &group->waiters;
    while (*link != &waiter) {
        link = &(*link)->next;
    }
    *link = waiter.next;
    --group->count;
    pthread_mutex_unlock(&lock);

    if (error && error != ETIMEDOUT) {
        fault(RADIO_OSI_EVENT_THREAD_ERROR);
        return 0;
    }
    return result;
}

int radio_osi_event_wire(struct wifi_osi_funcs_t *adapter, uint32_t tick_ns,
                         radio_osi_event_fault_fn handler)
{
    if (!adapter || adapter->_version != ESP_WIFI_OS_ADAPTER_VERSION || !tick_ns || tick_ns > UINT32_C(1000000000)) {
        return EINVAL;
    }
    if (tick_duration_ns) {
        return EALREADY;
    }
    pthread_condattr_t attr;
    int error = pthread_condattr_init(&attr);
    if (error) {
        return error;
    }
    error = pthread_condattr_setclock(&attr, CLOCK_MONOTONIC);
    if (!error) {
        error = pthread_cond_init(&changed, &attr);
    }
    pthread_condattr_destroy(&attr);
    if (error) {
        return error;
    }

    tick_duration_ns = tick_ns;
    report_fault = handler;
    adapter->_event_group_create = event_create;
    adapter->_event_group_delete = event_delete;
    adapter->_event_group_set_bits = event_set;
    adapter->_event_group_clear_bits = event_clear;
    adapter->_event_group_wait_bits = event_wait;
    return 0;
}

#ifdef RADIO_OSI_EVENT_TEST
unsigned radio_osi_event_test_waiters(void *event)
{
    struct group *group = lock_group(event, 0);
    if (!group) {
        return 0;
    }
    unsigned count = group->count;
    pthread_mutex_unlock(&lock);
    return count;
}
#endif
