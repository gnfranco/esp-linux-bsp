/* SPDX-License-Identifier: Apache-2.0 */
#ifndef RADIO_OSI_TASK_TIME_H
#define RADIO_OSI_TASK_TIME_H

#include "wifi_os_adapter.h"

/*
 * Call once from a single initialization thread before publishing the table.
 * Returns false for a null table, a version mismatch, a zero period, or a
 * second installation. A failed installation leaves the table untouched.
 * Thread-context callbacks only. Conversion returns -1 on signed overflow.
 * Delay and timestamp failures terminate the process.
 */
bool radio_osi_task_time_wire(wifi_osi_funcs_t *osi, uint32_t tick_period_ms);

#endif
