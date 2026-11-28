/* SPDX-License-Identifier: Apache-2.0 */
#ifndef S31_RADIO_OSI_SEM_H
#define S31_RADIO_OSI_SEM_H

#include "wifi_os_adapter.h"

/*
 * Process-wide, one-time wiring. Call before publishing the adapter table.
 * The caller supplies the WiFi tick rate. A rejected call leaves the table
 * untouched. Zero ticks polls and UINT32_MAX waits indefinitely.
 *
 * Thread context only. Callbacks require pthread cancellation disabled.
 * Handles are opaque tokens and must never be dereferenced. A thread owns
 * its lazily allocated WiFi semaphore until exit. Explicit deletion of
 * that semaphore is rejected. Exit closes it to wake blocked borrowers
 * and drains all borrowers before destroying it.
 */
bool s31_radio_osi_sem_wire(wifi_osi_funcs_t *adapter, uint32_t tick_hz);

/*
 * Sticky fault for invalid callback usage or underlying semaphore errors.
 * Existing valid handles still support operations and cleanup after a fault.
 * A full semaphore, a timed-out or nonblocking take, and slot exhaustion
 * report failure through the callback return without latching a fault.
 */
bool s31_radio_osi_sem_faulted(void);

#endif
