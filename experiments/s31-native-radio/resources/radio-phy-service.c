/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L
#include "radio-phy-service.h"

#include <errno.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>

static _Atomic uint32_t crystal_mhz;

int phy_printf(const char *format, ...)
{
    if (!format) {
        errno = EINVAL;
        return -1;
    }
    va_list args;
    va_start(args, format);
    flockfile(stderr);
    int count = vfprintf(stderr, format, args);
    int write_errno = errno;
    if (fflush(stderr) == EOF && count >= 0) {
        count = -1;
        write_errno = errno;
    }
    funlockfile(stderr);
    va_end(args);
    if (count < 0)
        errno = write_errno;
    return count;
}

bool radio_phy_clock_init(uint32_t observed_hz)
{
    uint32_t unset = 0;
    return observed_hz == 40000000 &&
           atomic_compare_exchange_strong(&crystal_mhz, &unset,
                                          observed_hz / 1000000);
}

uint32_t rtc_clk_xtal_freq_get(void)
{
    uint32_t mhz = atomic_load(&crystal_mhz);
    if (!mhz)
        abort();
    return mhz;
}

static pthread_once_t critical_once = PTHREAD_ONCE_INIT;
static pthread_mutex_t critical;

static void init_critical(void)
{
    pthread_mutexattr_t attr;
    if (pthread_mutexattr_init(&attr) ||
        pthread_mutexattr_settype(&attr, PTHREAD_MUTEX_ERRORCHECK) ||
        pthread_mutexattr_setrobust(&attr, PTHREAD_MUTEX_ROBUST) ||
        pthread_mutex_init(&critical, &attr) ||
        pthread_mutexattr_destroy(&attr))
        abort();
}

void radio_phy_critical_enter(void)
{
    if (pthread_once(&critical_once, init_critical) ||
        pthread_mutex_lock(&critical))
        abort();
}

void radio_phy_critical_exit(void)
{
    if (pthread_once(&critical_once, init_critical) ||
        pthread_mutex_unlock(&critical))
        abort();
}
