/* SPDX-License-Identifier: Apache-2.0 */
#include "radio-phy-critical.h"
#include "radio-phy-service.h"
#include <stdbool.h>
#include <stdlib.h>

enum family { NONE, I2C, SDK };
static _Thread_local bool scope;
static _Thread_local enum family held;

void radio_phy_test_scope_enter(void)
{
    if (scope || held != NONE)
        abort();
    scope = true;
}

void radio_phy_test_scope_exit(void)
{
    if (!scope || held != NONE)
        abort();
    scope = false;
}

static void enter(enum family type)
{
    if (!scope || held != NONE)
        abort();
    radio_phy_critical_enter();
    held = type;
}

static void leave(enum family type)
{
    if (!scope || held != type)
        abort();
    radio_phy_critical_exit();
    held = NONE;
}

/* Pinned archive's weak direct call pairs consume no return token.
 * The C prototype remains provisional; this is a CPU-only ABI model. */
void phy_i2c_enter_critical(void)
{
    enter(I2C);
}

void phy_i2c_exit_critical(void)
{
    leave(I2C);
}

/* Exact public SDK callback signatures, zero token per pinned implementation. */
uint32_t phy_enter_critical(void)
{
    enter(SDK);
    return 0;
}

void phy_exit_critical(uint32_t level)
{
    if (level != 0)
        abort();
    leave(SDK);
}
