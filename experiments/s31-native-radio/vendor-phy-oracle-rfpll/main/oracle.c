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
typedef struct {
    int64_t us;
    uint32_t rf_pwc, ck0, ck1, ck2, ck3, hp, peri, ctrl1, conf1, conf2;
} power_sample_t;
typedef struct {
    power_sample_t before, after;
    uintptr_t caller;
    unsigned arg, in_cal;
} power_pair_t;
static power_pair_t power[8];
static unsigned power_calls;
static void power_sample(power_sample_t *s)
{
    s->us = esp_timer_get_time();
    s->rf_pwc = REG_READ(PMU_RF_PWC_REG);
    s->ck0 = REG_READ(PMU_CLK_STATE0_REG);
    s->ck1 = REG_READ(PMU_CLK_STATE1_REG);
    s->ck2 = REG_READ(PMU_CLK_STATE2_REG);
    s->ck3 = REG_READ(PMU_CLK_STATE3_REG);
    s->hp = REG_READ(PMU_HP_ACTIVE_HP_CK_POWER_REG);
    s->peri = REG_READ(PMU_ANA_PERI_PWR_CTRL_REG);
    s->ctrl1 = s->conf1 = s->conf2 = BAD;
    if ((REG_READ(MODEM_LPCON_CLK_CONF_REG) & MODEM_LPCON_CLK_I2C_MST_EN) &&
        (REG_READ(MODEM_SYSCON_CLK_CONF1_REG) & PHY_REQUIRED) == PHY_REQUIRED) {
        s->ctrl1 = REG_READ(I2C_ANA_MST_I2C_CTRL_REG(1));
        s->conf1 = REG_READ(I2C_ANA_MST_ANA_CONF1_REG);
        s->conf2 = REG_READ(I2C_ANA_MST_ANA_CONF2_REG);
    }
}
extern void __real_phy_open_i2c_xpd_new(int);
void __wrap_phy_open_i2c_xpd_new(int arg)
{
    unsigned slot = __atomic_fetch_add(&power_calls, 1, __ATOMIC_RELAXED);
    if (slot < 8) {
        power[slot].caller = (uintptr_t)__builtin_return_address(0);
        power[slot].arg = arg;
        power[slot].in_cal = in_cal;
        power_sample(&power[slot].before);
    }
    __real_phy_open_i2c_xpd_new(arg);
    if (slot < 8)
        power_sample(&power[slot].after);
}
static void power_dump(unsigned i, const char *phase, const power_sample_t *s)
{
    printf("S31_POWER %u %s us=%" PRId64 " rf=%08" PRIx32
           " ck0=%08" PRIx32 " ck1=%08" PRIx32 " ck2=%08" PRIx32
           " ck3=%08" PRIx32 " hp=%08" PRIx32 " peri=%08" PRIx32
           " ctrl1=%08" PRIx32 " conf1=%08" PRIx32 " conf2=%08" PRIx32 "\n",
           i, phase, s->us, s->rf_pwc, s->ck0, s->ck1, s->ck2, s->ck3,
           s->hp, s->peri, s->ctrl1, s->conf1, s->conf2);
}

/* Observe only already-qualified registers; do not write MMIO.
 * Capture in memory, print only after the official Wi-Fi API completes.
 * Wrappers preserve the RV32 integer ABI; private call sites are pinned
 * by linked ELF inspection, not assumed to be public APIs.
 */
#define TRACE_CAP 64
typedef struct {
    unsigned id, caller, arg0, arg1, arg2, ret0, done;
    power_sample_t before, after;
} trace_pair_t;
static trace_pair_t trace[TRACE_CAP];
static unsigned trace_count;
static const char *const trace_names[] = {
    "phy_pbus_clear_reg",
    "phy_i2c_clk_sel",
    "phy_i2c_bbpll_set",
    "phy_adc_rate_set",
    "phy_i2cmst_reg_init",
    "phy_pwdet_reg_init",
    "phy_fe_reg_init",
    "phy_tsens_read_init",
    "phy_tx_pwctrl_bg_init",
    "phy_i2c_rc_cal_set",
    "phy_filter_dcap_set",
    "phy_i2c_init1",
    "phy_rfpll_chgp_cal",
};
unsigned oracle_trace_enter(unsigned id, unsigned caller, const uint32_t *args)
{
    if (!in_cal)
        return 0;
    unsigned slot = __atomic_fetch_add(&trace_count, 1, __ATOMIC_RELAXED);
    if (slot >= TRACE_CAP)
        return 0;
    trace_pair_t *p = &trace[slot];
    p->id = id;
    p->caller = caller;
    p->arg0 = args[0];
    p->arg1 = args[1];
    p->arg2 = args[2];
    power_sample(&p->before);
    return slot + 1;
}
void oracle_trace_exit(unsigned token, uint32_t ret)
{
    if (!token || token > TRACE_CAP)
        return;
    trace_pair_t *p = &trace[token - 1];
    p->ret0 = ret;
    power_sample(&p->after);
    p->done = 1;
}
static void trace_dump(void)
{
    for (unsigned i = 0; i < trace_count && i < TRACE_CAP; ++i) {
        const trace_pair_t *p = &trace[i];
        printf("S31_TRACE idx=%u name=%s caller=%08x args=%08x/%08x/%08x ret=%08x done=%u\n",
               i+1, trace_names[p->id], p->caller, p->arg0, p->arg1,
               p->arg2, p->ret0, p->done);
        power_dump(i+1, "trace-entry", &p->before);
        power_dump(i+1, "trace-return", &p->after);
    }
    printf("S31_TRACE_END count=%u\n", trace_count);
}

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
    for (unsigned j = 0; j < power_calls && j < 8; ++j) {
        printf("S31_POWER_CALL idx=%u in_cal=%u arg=%u caller=%08" PRIxPTR "\n",
               j + 1, power[j].in_cal, power[j].arg, power[j].caller);
        power_dump(j + 1, "entry", &power[j].before);
        power_dump(j + 1, "return", &power[j].after);
    }
    trace_dump();
    printf("S31_POWER_END calls=%u\n", power_calls);
    printf("S31_ORACLE_END calls=%u bias_calls=%u mode=%d result=%d\n", calls, bias_calls, mode, result);
}
