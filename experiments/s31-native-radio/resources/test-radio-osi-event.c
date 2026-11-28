/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L

#include "radio-osi-event.h"
#include "wifi_os_adapter.h"

#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <time.h>

#define TICK_NS UINT32_C(2000000)
#define HIGH_BIT UINT32_C(0x800000)

static wifi_osi_funcs_t adapter;
static atomic_uint faults;
static atomic_int last_fault;

static void record_fault(enum radio_osi_event_fault reason)
{
    atomic_store(&last_fault, reason);
    atomic_fetch_add(&faults, 1);
}

static void expect_fault(unsigned previous, enum radio_osi_event_fault reason)
{
    assert(atomic_load(&faults) == previous + 1);
    assert(atomic_load(&last_fault) == (int)reason);
}

static int32_t event_post_sentinel(const char *base, int32_t id, void *data,
                                   size_t size, uint32_t ticks)
{
    (void)base;
    (void)id;
    (void)data;
    (void)size;
    (void)ticks;
    return -1;
}

static uint64_t monotonic_ns(void)
{
    struct timespec now;
    assert(clock_gettime(CLOCK_MONOTONIC, &now) == 0);
    return (uint64_t)now.tv_sec * UINT64_C(1000000000) + now.tv_nsec;
}

struct wait_call {
    void *event;
    uint32_t mask;
    int clear;
    int all;
    uint32_t result;
};

static void *run_wait(void *context)
{
    assert(pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL) == 0);
    struct wait_call *call = context;
    call->result = adapter._event_group_wait_bits(call->event, call->mask,
                                                  call->clear, call->all,
                                                  UINT32_MAX);
    return NULL;
}

static void wait_until_registered(void *event, unsigned count)
{
    uint64_t deadline = monotonic_ns() + UINT64_C(2000000000);
    const struct timespec pause = { .tv_nsec = 1000000 };
    while (radio_osi_event_test_waiters(event) != count) {
        assert(monotonic_ns() < deadline);
        nanosleep(&pause, NULL);
    }
}

static void test_simultaneous_waiters(void)
{
    void *event = adapter._event_group_create();
    assert(event);
    assert(adapter._event_group_set_bits(event, HIGH_BIT) == HIGH_BIT);
    struct wait_call calls[] = {
        { .event = event, .mask = 5, .clear = 1 },
        { .event = event, .mask = 3, .clear = 1, .all = 1 },
        { .event = event, .mask = 2 },
        { .event = event, .mask = 12, .all = 1 },
    };
    pthread_t threads[sizeof(calls) / sizeof(calls[0])];
    for (unsigned i = 0; i < sizeof(calls) / sizeof(calls[0]); ++i) {
        assert(pthread_create(&threads[i], NULL, run_wait, &calls[i]) == 0);
    }
    wait_until_registered(event, 4);

    unsigned previous = atomic_load(&faults);
    adapter._event_group_delete(event);
    expect_fault(previous, RADIO_OSI_EVENT_BUSY);

    assert(adapter._event_group_set_bits(event, 3) == HIGH_BIT);
    for (unsigned i = 0; i < 3; ++i) {
        assert(pthread_join(threads[i], NULL) == 0);
        assert(calls[i].result == (HIGH_BIT | 3));
    }
    assert(radio_osi_event_test_waiters(event) == 1);
    assert(adapter._event_group_set_bits(event, 12) == (HIGH_BIT | 12));
    assert(pthread_join(threads[3], NULL) == 0);
    assert(calls[3].result == (HIGH_BIT | 12));
    adapter._event_group_delete(event);
}

static void test_timeout_and_clear(void)
{
    void *event = adapter._event_group_create();
    assert(event);
    assert(adapter._event_group_set_bits(event, HIGH_BIT | 1) == (HIGH_BIT | 1));

    uint64_t start = monotonic_ns();
    assert(adapter._event_group_wait_bits(event, 3, 1, 1, 15) == (HIGH_BIT | 1));
    assert(monotonic_ns() - start >= UINT64_C(15) * TICK_NS);
    assert(adapter._event_group_wait_bits(event, 1, 1, 0, 0) == (HIGH_BIT | 1));
    assert(adapter._event_group_wait_bits(event, 1, 1, 0, 0) == HIGH_BIT);
    assert(adapter._event_group_clear_bits(event, 0) == HIGH_BIT);
    assert(adapter._event_group_clear_bits(event, HIGH_BIT) == HIGH_BIT);
    assert(adapter._event_group_clear_bits(event, HIGH_BIT) == 0);
    adapter._event_group_delete(event);
}

static void test_handles_and_capacity(void)
{
    void *stale = adapter._event_group_create();
    assert(stale);
    adapter._event_group_delete(stale);

    void *events[RADIO_OSI_EVENT_MAX_GROUPS];
    for (unsigned i = 0; i < RADIO_OSI_EVENT_MAX_GROUPS; ++i) {
        events[i] = adapter._event_group_create();
        assert(events[i] && events[i] != stale);
    }

    unsigned previous = atomic_load(&faults);
    assert(adapter._event_group_create() == NULL);
    expect_fault(previous++, RADIO_OSI_EVENT_CAPACITY);
    assert(adapter._event_group_set_bits(stale, 1) == 0);
    expect_fault(previous++, RADIO_OSI_EVENT_INVALID_HANDLE);
    assert(adapter._event_group_clear_bits(NULL, 1) == 0);
    expect_fault(previous++, RADIO_OSI_EVENT_INVALID_HANDLE);
    assert(adapter._event_group_wait_bits(stale, 1, 0, 0, UINT32_MAX) == 0);
    expect_fault(previous++, RADIO_OSI_EVENT_INVALID_HANDLE);
    adapter._event_group_delete(stale);
    expect_fault(previous++, RADIO_OSI_EVENT_INVALID_HANDLE);
    assert(adapter._event_group_set_bits(events[0], UINT32_C(0x01000000)) == 0);
    expect_fault(previous++, RADIO_OSI_EVENT_INVALID_BITS);
    assert(adapter._event_group_wait_bits(events[0], 0, 0, 1, 0) == 0);
    expect_fault(previous, RADIO_OSI_EVENT_INVALID_BITS);

    for (unsigned i = 0; i < RADIO_OSI_EVENT_MAX_GROUPS; ++i) {
        assert(adapter._event_group_clear_bits(events[i], RADIO_OSI_EVENT_BITS) == 0);
        adapter._event_group_delete(events[i]);
    }
}

int main(void)
{
    assert(pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL) == 0);
    adapter._event_post = event_post_sentinel;
    adapter._version = 0;
    assert(radio_osi_event_wire(&adapter, TICK_NS, record_fault) == EINVAL);
    adapter._version = ESP_WIFI_OS_ADAPTER_VERSION;
    assert(radio_osi_event_wire(&adapter, 0, record_fault) == EINVAL);
    assert(radio_osi_event_wire(&adapter, TICK_NS, record_fault) == 0);
    assert(adapter._event_post == event_post_sentinel);
    assert(adapter._version == ESP_WIFI_OS_ADAPTER_VERSION);
    test_simultaneous_waiters();
    test_timeout_and_clear();
    test_handles_and_capacity();
    return 0;
}
