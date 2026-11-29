/* SPDX-License-Identifier: Apache-2.0 */
#ifndef S31_RADIO_PHY_CRITICAL_H
#define S31_RADIO_PHY_CRITICAL_H
#include <stdint.h>

/* CPU-only test scope. No hardware grant or RF permission.
 * Same-thread entry/exit, cancellation disabled, no signal/ISR use.
 * Cannot nest or switch callback families inside a critical section. */
void radio_phy_test_scope_enter(void);
void radio_phy_test_scope_exit(void);
void phy_i2c_enter_critical(void);
void phy_i2c_exit_critical(void);
uint32_t phy_enter_critical(void);
void phy_exit_critical(uint32_t level);
#endif
