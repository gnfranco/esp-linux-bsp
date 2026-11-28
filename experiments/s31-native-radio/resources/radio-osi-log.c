/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L
#include "radio-osi-log.h"
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>

_Static_assert(ESP_WIFI_OS_ADAPTER_VERSION == 9, "OSI v9 required");
static bool wired;
static void log_writev(unsigned int level, const char *tag,
                       const char *format, va_list args)
{
    (void)level;
    (void)tag;
    if (!format) abort();
    /* Keep each callback atomic relative to stdio users of stderr.
     * Do not assume the vendor's prefix/body/suffix sequence is atomic. */
    flockfile(stderr);
    int rc = vfprintf(stderr, format, args);
    int flush = fflush(stderr);
    funlockfile(stderr);
    if (rc < 0 || flush == EOF) abort();
}
static void log_write(unsigned int level, const char *tag,
                      const char *format, ...)
{
    va_list args;
    va_start(args, format);
    log_writev(level, tag, format, args);
    va_end(args);
}
bool radio_osi_log_wire(wifi_osi_funcs_t *osi)
{
    if (!osi || osi->_version != ESP_WIFI_OS_ADAPTER_VERSION || wired ||
        osi->_log_write || osi->_log_writev) return false;
    osi->_log_write = log_write;
    osi->_log_writev = log_writev;
    wired = true;
    return true;
}
