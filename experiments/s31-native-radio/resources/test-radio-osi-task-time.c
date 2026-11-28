/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L

#include "radio-osi-task-time.h"

#include <assert.h>
#include <stdio.h>
#include <time.h>

static void untouched_delay(uint32_t ticks)
{
    (void)ticks;
}

static void untouched_delete(void *task)
{
    (void)task;
}

static int64_t monotonic_ns(void)
{
    struct timespec now;
    assert(clock_gettime(CLOCK_MONOTONIC, &now) == 0);
    return (int64_t)now.tv_sec * 1000000000 + now.tv_nsec;
}

int main(int argc, char **argv)
{
    (void)argv;
    /* Each invocation installs one period. Exercise the signed limit at 1 ms. */
    uint32_t period = argc == 1 ? 10 : 1;
    wifi_osi_funcs_t osi = {
        ._version = 8,
        ._task_delete = untouched_delete,
        ._task_delay = untouched_delay,
        ._magic = 123,
    };
    assert(!radio_osi_task_time_wire(NULL, period));
    assert(!radio_osi_task_time_wire(&osi, period));
    osi._version = ESP_WIFI_OS_ADAPTER_VERSION;
    assert(!radio_osi_task_time_wire(&osi, 0));
    assert(osi._task_delay == untouched_delay);

    assert(radio_osi_task_time_wire(&osi, period));
    assert(osi._version == ESP_WIFI_OS_ADAPTER_VERSION);
    assert(osi._magic == 123);
    assert(osi._task_delete == untouched_delete);
    wifi_osi_funcs_t second = { ._version = ESP_WIFI_OS_ADAPTER_VERSION };
    assert(!radio_osi_task_time_wire(&second, period));
    assert(second._task_delay == NULL);
    assert(!radio_osi_task_time_wire(&osi, period + 1));

    assert(osi._task_ms_to_tick(0) == 0);
    assert(osi._task_ms_to_tick(period - 1) == 0);
    assert(osi._task_ms_to_tick(period) == 1);
    assert(osi._task_ms_to_tick(2 * period - 1) == 1);
    assert(osi._task_ms_to_tick(2 * period) == 2);
    if (period == 1) {
        assert(osi._task_ms_to_tick(INT32_MAX) == INT32_MAX);
        assert(osi._task_ms_to_tick((uint32_t)INT32_MAX + 1) == -1);
        assert(osi._task_ms_to_tick(UINT32_MAX) == -1);
    } else {
        assert(osi._task_ms_to_tick(UINT32_MAX) == (int32_t)(UINT32_MAX / period));
    }

    osi._task_delay(0);
    int64_t start_ns = monotonic_ns();
    int64_t start_us = osi._esp_timer_get_time();
    uint32_t start_ms = osi._log_timestamp();
    osi._task_delay(3);
    uint32_t end_ms = osi._log_timestamp();
    int64_t end_us = osi._esp_timer_get_time();
    int64_t end_ns = monotonic_ns();
    assert(start_us >= start_ns / 1000);
    assert(end_us <= end_ns / 1000);
    assert(end_ns - start_ns >= (int64_t)3 * period * 1000000);
    assert(end_us - start_us >= (int64_t)3 * period * 1000);
    assert((uint32_t)(end_ms - start_ms) <= (uint64_t)(end_ns / 1000000 - start_ns / 1000000));
    assert((uint32_t)(end_ms - start_ms) >= 3 * period);
    puts("radio OSI task/time tests passed");
    return 0;
}
