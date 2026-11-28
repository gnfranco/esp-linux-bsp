/* SPDX-License-Identifier: Apache-2.0 */
#ifndef RADIO_OSI_EVENT_H
#define RADIO_OSI_EVENT_H

#include <stdint.h>

#define RADIO_OSI_EVENT_BITS UINT32_C(0x00ffffff)
#define RADIO_OSI_EVENT_MAX_GROUPS 8
#define RADIO_OSI_EVENT_MAX_WAITERS 16 /* Per group. */

struct wifi_osi_funcs_t;

enum radio_osi_event_fault {
    RADIO_OSI_EVENT_INVALID_HANDLE,
    RADIO_OSI_EVENT_INVALID_BITS,
    RADIO_OSI_EVENT_BUSY,
    RADIO_OSI_EVENT_CAPACITY,
    RADIO_OSI_EVENT_CLOCK_ERROR,
    RADIO_OSI_EVENT_THREAD_ERROR,
};

typedef void (*radio_osi_event_fault_fn)(enum radio_osi_event_fault fault);

/*
 * Configure once at startup, before publishing the adapter or invoking its
 * callbacks. tick_ns is the duration of one finite wait tick. A null fault
 * hook aborts on faults. A returning hook gets NULL/zero for failed create
 * or bit operations, and a failed delete leaves the group intact. Hooks may
 * run concurrently and are invoked outside the service lock.
 *
 * All callbacks are for thread context. Calling threads must not be canceled
 * while inside the service. Handles are opaque tokens and must never be
 * dereferenced. UINT32_MAX waits forever.
 *
 * Returns zero on success or a POSIX error number on configuration failure.
 * Only the five event-group callbacks are installed.
 */
int radio_osi_event_wire(struct wifi_osi_funcs_t *adapter, uint32_t tick_ns,
                         radio_osi_event_fault_fn fault);

#ifdef RADIO_OSI_EVENT_TEST
unsigned radio_osi_event_test_waiters(void *event);
#endif

#endif
