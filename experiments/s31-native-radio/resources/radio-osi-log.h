/* SPDX-License-Identifier: Apache-2.0 */
#ifndef RADIO_OSI_LOG_H
#define RADIO_OSI_LOG_H
#include "wifi_os_adapter.h"

/* Thread context only; caller must disable cancellation. Forward the format
 * verbatim to stderr, no extra tag prefix, no IDF tag-level filtering.
 * The vendor wifi_log supplies its own prefix in a separate callback.
 * Invalid format pointer or I/O error terminates the experimental runtime.
 * Wire once, before publication; this is not an ISR-safe logging service.
 */
bool radio_osi_log_wire(wifi_osi_funcs_t *osi);
#endif
