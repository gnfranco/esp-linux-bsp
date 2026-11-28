/* SPDX-License-Identifier: Apache-2.0 */
#ifndef RADIO_OSI_QUEUE_H
#define RADIO_OSI_QUEUE_H

#include "wifi_os_adapter.h"

#define RADIO_OSI_QUEUE_MAX_QUEUES 32
#define RADIO_OSI_QUEUE_MAX_BYTES (64U * 1024U)

/* Call before publishing ops to worker threads. The first successful wiring
 * sets the process-wide tick duration. Later calls must use the same duration.
 * Experimental process-wide budget includes metadata and item storage.
 * All queue calls require thread context with pthread cancellation disabled.
 * Delete aborts if an operation is blocked on the queue. Invalid handles
 * return zero for send, receive and count, and are ignored by delete.
 * Handles are opaque and must never be dereferenced.
 */
bool radio_osi_queue_wire(wifi_osi_funcs_t *ops, uint64_t tick_ns);

#endif
