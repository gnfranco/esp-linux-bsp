/* SPDX-License-Identifier: Apache-2.0 */
#ifndef S31_RADIO_PHY_SERVICE_H
#define S31_RADIO_PHY_SERVICE_H

#include <stdbool.h>
#include <stdint.h>

/* Linux thread context only, cancellation disabled. One flushed stderr write
 * per call. A formatting, output or flush error returns a negative value. */
int phy_printf(const char *format, ...) __attribute__((format(printf, 1, 2)));

/* Caller must qualify the board crystal observation independently. One
 * successful initialization per process. The getter aborts before setup. */
bool radio_phy_clock_init(uint32_t observed_hz);
uint32_t rtc_clk_xtal_freq_get(void);

/* Process-local PHY I2C exclusion prototype. Pair on the same thread.
 * Reentry, unmatched exit and owner death fail closed. */
void radio_phy_critical_enter(void);
void radio_phy_critical_exit(void);

#endif
