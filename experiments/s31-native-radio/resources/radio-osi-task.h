/* SPDX-License-Identifier: Apache-2.0 */
#ifndef RADIO_OSI_TASK_H
#define RADIO_OSI_TASK_H
#include "wifi_os_adapter.h"

/* Experimental single-worker, controller-only creation, SCHED_OTHER.
 * Explicit logical core mapping; core_id >= 2 means no affinity.
 * Not FreeRTOS scheduling, ISR, or arbitrary remote deletion.
 * Initialize once before any table publication. Do not publish to vendor.
 */
bool radio_osi_task_wire(wifi_osi_funcs_t *osi, int32_t max_priorities,
                         int cpu0, int cpu1);
/* Controller-only: joins a worker that has reached its exit handler.
 * False if still running; join includes TLS teardown and can block.
 * The caller must use an external watchdog for bounded shutdown.
 */
bool radio_osi_task_quiescent(void);
#endif
