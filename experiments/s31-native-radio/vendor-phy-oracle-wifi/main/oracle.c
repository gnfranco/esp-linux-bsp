/* SPDX-License-Identifier: Apache-2.0 */
/* Standalone ESP-IDF reference. Never run concurrently with Linux. */
#include <inttypes.h>
#include <stdio.h>
#include "esp_phy_init.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_private/phy.h"
#include "esp_timer.h"
#include "soc/soc.h"
#include "soc/pmu_reg.h"
#include "modem/modem_lpcon_reg.h"
#include "modem/modem_syscon_reg.h"
#include "modem/i2c_ana_mst_reg.h"

#define PHY_REQUIRED 0x0038e5ffU
#define BAD 0xffffffffU

typedef struct {
    int64_t us;
    uint32_t lp, clk0, clk1, pmu1c, pmu208;
    uint32_t ctrl0, ctrl1, conf1, conf2, fe400, fe800;
    unsigned valid;
} sample_t;

#define BIAS_CAPACITY 4U
typedef struct {
    sample_t before, after;
    uintptr_t caller;
    unsigned in_cal;
} bias_pair_t;
static sample_t before, after;
static bias_pair_t bias[BIAS_CAPACITY];
static unsigned in_cal;
static unsigned calls, bias_calls;
static int result, mode;

static void sample(sample_t *s)
{
    s->us = esp_timer_get_time();
    s->lp = REG_READ(MODEM_LPCON_CLK_CONF_REG);
    s->clk0 = REG_READ(MODEM_SYSCON_CLK_CONF_REG);
    s->clk1 = REG_READ(MODEM_SYSCON_CLK_CONF1_REG);
    s->pmu1c = REG_READ(PMU_HP_ACTIVE_HP_CK_POWER_REG);
    s->pmu208 = REG_READ(PMU_ANA_PERI_PWR_CTRL_REG);
    s->ctrl0 = s->ctrl1 = s->conf1 = s->conf2 = BAD;
    s->fe400 = s->fe800 = BAD;
    /* Only observe analog controller while its gate and PHY clock
     * contract are present. No slave transactions or new MMIO writes. */
    if ((s->lp & MODEM_LPCON_CLK_I2C_MST_EN) &&
        (s->clk1 & PHY_REQUIRED) == PHY_REQUIRED) {
        s->ctrl0 = REG_READ(I2C_ANA_MST_I2C_CTRL_REG(0));
        s->ctrl1 = REG_READ(I2C_ANA_MST_I2C_CTRL_REG(1));
        s->conf1 = REG_READ(I2C_ANA_MST_ANA_CONF1_REG);
        s->conf2 = REG_READ(I2C_ANA_MST_ANA_CONF2_REG);
        s->fe400 = REG_READ(0x20107400U);
        s->fe800 = REG_READ(0x20107800U);
        s->valid = 1;
    }
}

extern int __real_register_chipv7_phy(const esp_phy_init_data_t *,
                                    esp_phy_calibration_data_t *,
                                    esp_phy_calibration_mode_t);
int __wrap_register_chipv7_phy(const esp_phy_init_data_t *init,
                             esp_phy_calibration_data_t *cal,
                             esp_phy_calibration_mode_t calmode)
{
    ++calls;
    mode = calmode;
    sample(&before);
    in_cal = 1;
    result = __real_register_chipv7_phy(init, cal, calmode);
    in_cal = 0;
    sample(&after);
    return result;
}

/*
 * Private vendor symbol: RV32 calling convention, one observed argument.
 * Both pinned archives call it from phy_rf_init; the return is unused.
 * Preserve a0 across the instrumentation. Verify linkage in the ELF.
 */
extern uint32_t __real_phy_bias_reg_set(uint32_t arg);
uint32_t __wrap_phy_bias_reg_set(uint32_t arg)
{
    uint32_t ret;
    unsigned slot = __atomic_fetch_add(&bias_calls, 1, __ATOMIC_RELAXED);
    if (slot < BIAS_CAPACITY) {
        bias[slot].caller = (uintptr_t)__builtin_return_address(0);
        bias[slot].in_cal = in_cal;
        sample(&bias[slot].before);
    }
    ret = __real_phy_bias_reg_set(arg);
    if (slot < BIAS_CAPACITY)
        sample(&bias[slot].after);
    return ret;
}

static void dump(const char *phase, const sample_t *s)
{
    printf("S31_ORACLE %s us=%" PRId64 " lp=%08" PRIx32
           " clk0=%08" PRIx32 " clk1=%08" PRIx32
           " pmu1c=%08" PRIx32 " pmu208=%08" PRIx32
           " ana_valid=%u ctrl0=%08" PRIx32 " ctrl1=%08" PRIx32
           " conf1=%08" PRIx32 " conf2=%08" PRIx32
           " fe400=%08" PRIx32 " fe800=%08" PRIx32 "\n",
           phase, s->us, s->lp, s->clk0, s->clk1,
           s->pmu1c, s->pmu208, s->valid, s->ctrl0, s->ctrl1,
           s->conf1, s->conf2, s->fe400, s->fe800);
}

void app_main(void)
{
    puts("S31_ORACLE_BEGIN official PHY; no association or scan");
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    cfg.nvs_enable = 0;
    puts("S31_WIFI_INIT_BEGIN");
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    puts("S31_WIFI_INIT_PASS");
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    puts("S31_WIFI_START_BEGIN");
    ESP_ERROR_CHECK(esp_wifi_start());
    puts("S31_WIFI_START_PASS");
    ESP_ERROR_CHECK(esp_wifi_stop());
    ESP_ERROR_CHECK(esp_wifi_deinit());
    puts("S31_WIFI_STOP_DEINIT_PASS");
    dump("entry", &before);
    dump("return", &after);
    for (unsigned j = 0; j < bias_calls && j < BIAS_CAPACITY; ++j) {
        char label[32];
        printf("S31_BIAS_CALL idx=%u in_cal=%u caller=%08" PRIxPTR "\n",
               j + 1, bias[j].in_cal, bias[j].caller);
        snprintf(label, sizeof(label), "bias-entry-%u", j + 1);
        dump(label, &bias[j].before);
        snprintf(label, sizeof(label), "bias-return-%u", j + 1);
        dump(label, &bias[j].after);
    }
    printf("S31_ORACLE_END calls=%u bias_calls=%u mode=%d result=%d\n", calls, bias_calls, mode, result);
}
