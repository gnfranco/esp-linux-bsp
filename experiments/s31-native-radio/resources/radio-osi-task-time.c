/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L

#include "radio-osi-task-time.h"

#include <errno.h>
#include <sched.h>
#include <stdlib.h>
#include <time.h>

_Static_assert(ESP_WIFI_OS_ADAPTER_VERSION == 9, "requires Wi-Fi OSI v9");

#define NS_PER_SECOND INT64_C(1000000000)
#define NS_PER_MS INT64_C(1000000)
#define US_PER_SECOND INT64_C(1000000)

static uint32_t period_ms;

static struct timespec monotonic_now(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0)
        abort();
    return now;
}

static int32_t task_ms_to_tick(uint32_t ms)
{
    uint32_t ticks = ms / period_ms;
    return ticks <= INT32_MAX ? (int32_t)ticks : -1;
}

static void task_delay(uint32_t ticks)
{
    if (ticks == 0) {
        if (sched_yield() != 0)
            abort();
        return;
    }

    struct timespec now = monotonic_now();
    uint64_t delay_ms = (uint64_t)ticks * period_ms;
    int64_t delay_ns;
    int64_t deadline_ns;

    /* Linux stores absolute timer deadlines in signed 64-bit nanoseconds. */
    if (__builtin_mul_overflow(delay_ms, NS_PER_MS, &delay_ns) ||
        __builtin_mul_overflow(now.tv_sec, NS_PER_SECOND, &deadline_ns) ||
        __builtin_add_overflow(deadline_ns, now.tv_nsec, &deadline_ns) ||
        __builtin_add_overflow(deadline_ns, delay_ns, &deadline_ns))
        abort();

    int64_t seconds = deadline_ns / NS_PER_SECOND;
    struct timespec deadline = {
        .tv_sec = (time_t)seconds,
        .tv_nsec = (long)(deadline_ns % NS_PER_SECOND),
    };
    if (deadline.tv_sec != seconds)
        abort();

    int rc;
    do {
        rc = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &deadline, NULL);
    } while (rc == EINTR);
    if (rc != 0)
        abort();
}

static int64_t timer_get_time(void)
{
    struct timespec now = monotonic_now();
    int64_t us;
    if (__builtin_mul_overflow(now.tv_sec, US_PER_SECOND, &us) ||
        __builtin_add_overflow(us, now.tv_nsec / 1000, &us))
        abort();
    return us;
}

static uint32_t log_timestamp(void)
{
    struct timespec now = monotonic_now();
    return (uint32_t)((uint64_t)now.tv_sec * 1000 + now.tv_nsec / NS_PER_MS);
}

bool radio_osi_task_time_wire(wifi_osi_funcs_t *osi, uint32_t tick_period_ms)
{
    if (!osi || osi->_version != ESP_WIFI_OS_ADAPTER_VERSION ||
        tick_period_ms == 0 || period_ms != 0)
        return false;

    period_ms = tick_period_ms;
    osi->_task_delay = task_delay;
    osi->_task_ms_to_tick = task_ms_to_tick;
    osi->_esp_timer_get_time = timer_get_time;
    osi->_log_timestamp = log_timestamp;
    return true;
}
