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

/* Wi-Fi-specific wrapper with two RV32 pointer words. Call once after
 * queue and allocator wiring; allocator must remain open until all queues
 * are deleted. Both wrapper and queue storage use internal calloc/free.
 * The wrapper pointer has caller-owned lifetime: drain all users before
 * delete; a stale wrapper address reused by the allocator is not detectable.
 * No ISR operations or physical DMA reachability are qualified.
 */
bool radio_osi_wifi_queue_wire(wifi_osi_funcs_t *ops);

#endif
