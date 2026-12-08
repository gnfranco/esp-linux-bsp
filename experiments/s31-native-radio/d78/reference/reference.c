#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <stddef.h>
#include "esp_private/esp_wifi_he_private.h"

#include "sdkconfig.h"
#include "esp_app_desc.h"
#include "esp_chip_info.h"
#include "esp_event.h"
#include "esp_phy_init.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "esp_private/esp_clk.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "soc/pmu_reg.h"
#include "soc/soc.h"
#include "modem/i2c_ana_mst_reg.h"
#include "modem/modem_lpcon_reg.h"
#include "modem/modem_syscon_reg.h"

#if !CONFIG_IDF_TARGET_ESP32S31 || !CONFIG_SOC_WIFI_HE_SUPPORT || CONFIG_PM_ENABLE
#error "D68-C requires the S31 HE metadata ABI and system PM disabled"
#endif

enum {
    CHANNEL = 7,
    MAC_BEACON_MIN = 24 + 12,  /* Management header plus fixed beacon fields. */
    WINDOW_US = 400000,
    MAX_WINDOW_US = 500000,
    MAX_SNAPSHOT_US = 10000,
    MAX_ENABLE_US = 100000,
    WORDS = 17,
    FULL_VALID = (1U << WORDS) - 1,
    COUNT_LIMIT = 65535,
};

#define D68_REG(index, reg, address) _Static_assert((reg) == (address), #reg);
#include "d68_vector.def"
#undef D68_REG

static const uint32_t registers[WORDS] = {
#define D68_REG(index, reg, address) [index] = (reg),
#include "d68_vector.def"
#undef D68_REG
};

_Static_assert(MODEM_LPCON_WIFI_LP_CLK_CONF_REG == 0x2010f00c, "S31 Wi-Fi LP route");

typedef struct {
    uint32_t words[WORDS];
    uint32_t attempted;
    uint32_t valid;
    int64_t begin_us;
    int64_t end_us;
    const char *reason;
    uint32_t lp_route;
    bool lp_route_valid;
} snapshot_t;

static uint32_t read_word(snapshot_t *s, unsigned index)
{
    uint32_t value = REG_READ(registers[index]);
    s->words[index] = value;
    s->attempted |= 1U << index;
    if (value != UINT32_MAX || index == 3 || index == 4) {
        s->valid |= 1U << index;
    }
    return value;
}

static bool domain_active(uint32_t state)
{
    const uint32_t required = PMU_STABLE_XPD_XTAL_STATE |
                              PMU_PMU_ICG_MODEM_SWITCH_STATE |
                              PMU_PMU_ANA_XPD_BB_I2C_STATE;
    const uint32_t blocked = PMU_PMU_ANA_I2C_ISO_EN_STATE |
                             PMU_PMU_ANA_I2C_RETENTION_STATE |
                             PMU_PMU_ICG_SLP_SEL_STATE;
    return (state & (required | blocked)) == required;
}

static bool rf_active(uint32_t state, uint32_t rf_power)
{
    return domain_active(state) && rf_power != UINT32_MAX &&
           (rf_power & PMU_XPD_RF_CIRCUIT_M) == PMU_XPD_RF_CIRCUIT_M;
}

static bool ana_active(uint32_t power, uint32_t gate)
{
    const uint32_t required = PMU_XPD_PERIF_I2C | PMU_RSTB_PERIF_I2C;
    return power != UINT32_MAX && gate != UINT32_MAX &&
           (power & required) == required &&
           (gate & MODEM_LPCON_CLK_I2C_MST_EN);
}

static bool live_rf_active(void)
{
    const uint32_t state = REG_READ(PMU_CLK_STATE0_REG);
    const uint32_t power = REG_READ(PMU_RF_PWC_REG);
    return rf_active(state, power);
}

static void snapshot(snapshot_t *s)
{
    s->begin_us = esp_timer_get_time();
    for (unsigned i = 0; i < 7; ++i) {
        read_word(s, i);
    }
    if (!rf_active(s->words[2], s->words[1]) || !live_rf_active()) {
        s->reason = "RF_POWER_GUARD";
    } else {
        for (unsigned i = 7; i < 12; ++i) {
            read_word(s, i);
        }
        if (!live_rf_active()) {
            s->reason = "RF_POWER_GUARD_CHANGED";
        } else if (!ana_active(s->words[6], s->words[10]) ||
                   !ana_active(REG_READ(PMU_ANA_PERI_PWR_CTRL_REG),
                               REG_READ(MODEM_LPCON_CLK_CONF_REG))) {
            s->reason = "ANA_POWER_GATE";
        } else {
            for (unsigned i = 12; i < WORDS; ++i) {
                read_word(s, i);
            }
            s->reason = s->valid == FULL_VALID ? "OK" : "SUSPECT_WORD";
        }
    }
    /* D70-A: one extra read only, in the same live domain and phase. */
    if (s->valid == FULL_VALID && live_rf_active() &&
        ana_active(REG_READ(PMU_ANA_PERI_PWR_CTRL_REG),
                   REG_READ(MODEM_LPCON_CLK_CONF_REG))) {
        s->lp_route = REG_READ(MODEM_LPCON_WIFI_LP_CLK_CONF_REG);
        s->lp_route_valid = s->lp_route != UINT32_MAX && live_rf_active() &&
            ana_active(REG_READ(PMU_ANA_PERI_PWR_CTRL_REG),
                       REG_READ(MODEM_LPCON_CLK_CONF_REG));
    }
    s->end_us = esp_timer_get_time();
}

typedef enum {
    BAD_METADATA,
    OTHER_MGMT,
    BEACON,
    COUNTERS,
} frame_class_t;

typedef struct {
    unsigned state, channel, second, sig_len, dump_len, fc, rejection;
} rx_diag_t;

static portMUX_TYPE counts_lock = portMUX_INITIALIZER_UNLOCKED;
static struct {
    bool open;
    bool saturated;
    int64_t begin_us;
    int64_t deadline_us;
    int64_t first_beacon_us;
    int64_t last_beacon_us;
    int64_t beacon_us[3];
    unsigned count[COUNTERS];
    unsigned diag_count;
    rx_diag_t diag[8];
} rx;

static frame_class_t classify(const wifi_promiscuous_pkt_t *pkt, rx_diag_t *d)
{
    d->state = pkt->rx_ctrl.rx_state;
    d->channel = pkt->rx_ctrl.channel;
    d->second = pkt->rx_ctrl.second;
    d->sig_len = pkt->rx_ctrl.sig_len;
    d->dump_len = pkt->rx_ctrl.dump_len;
    d->fc = 256; /* not read */
    d->rejection = (d->state != 0 ? 1U : 0U) |
                   (d->channel != CHANNEL ? 2U : 0U) |
                   (d->second != 0 ? 4U : 0U) |
                   (d->dump_len < MAC_BEACON_MIN ? 8U : 0U) |
                   (d->sig_len < MAC_BEACON_MIN ? 16U : 0U) |
                   ((d->dump_len > d->sig_len + 4U ||
                     d->sig_len > d->dump_len + 4U) ? 32U : 0U);

    /* Both reported lengths must cover the fixed beacon fields.
     * The S31 08e0d30a physical callback reported sig_len=234 and
     * dump_len=238 (the reverse of the presumed FCS relationship).
     * Accept either representation within one FCS, and inspect only
     * the frame-control octet, never the claimed trailing bytes. */
    if (d->rejection) {
        return BAD_METADATA;
    }
    d->fc = pkt->payload[0];
    return d->fc == 0x80 ? BEACON : OTHER_MGMT;
}

static void receive(void *buffer, wifi_promiscuous_pkt_type_t type)
{
    if (type != WIFI_PKT_MGMT || buffer == NULL) {
        return;
    }
    const int64_t now = esp_timer_get_time();
    portENTER_CRITICAL(&counts_lock);
    if (rx.open && now >= rx.begin_us && now < rx.deadline_us) {
        rx_diag_t diag;
        const frame_class_t kind = classify(buffer, &diag);
        if (rx.diag_count < sizeof(rx.diag) / sizeof(rx.diag[0])) {
            rx.diag[rx.diag_count++] = diag;
        }
        if (rx.count[kind] < COUNT_LIMIT) {
            ++rx.count[kind];
        } else {
            rx.saturated = true;
        }
        if (kind == BEACON) {
            if (rx.first_beacon_us == 0) {
                rx.first_beacon_us = now;
            }
            rx.last_beacon_us = now;
            if (rx.count[BEACON] <= 3)
                rx.beacon_us[rx.count[BEACON] - 1] = now;
        }
    }
    portEXIT_CRITICAL(&counts_lock);
}

static void print_snapshot(const char *phase, const snapshot_t *s)
{
    printf("D68C v1 phase=%s begin_us=%" PRId64 " end_us=%" PRId64
           " attempted=%05" PRIx32 " valid=%05" PRIx32 " reason=%s LOCK_UNKNOWN words=",
           phase, s->begin_us, s->end_us, s->attempted, s->valid, s->reason);
    for (unsigned i = 0; i < WORDS; ++i) {
        printf("%s%08" PRIx32, i ? "/" : "", s->words[i]);
    }
    puts("");
    printf("D70_IDF_LP_ROUTE phase=%s addr=2010f00c begin_us=%" PRId64
           " end_us=%" PRId64 " valid=%u raw=%08" PRIx32 "\n",
           phase, s->begin_us, s->end_us, (unsigned)s->lp_route_valid,
           s->lp_route);
}

/* D74: one SDK-mediated observation, never from the RX callback. */
_Static_assert(sizeof(esp_test_hw_rx_statistics_t) == 92, "S31 statistics ABI");
_Static_assert(offsetof(esp_test_hw_rx_statistics_t, rx_mpdu) == 12, "S31 MPDU offset");
_Static_assert(offsetof(esp_test_hw_rx_statistics_t, rx_end_cnt) == 14, "S31 RX end offset");
_Static_assert(offsetof(esp_test_hw_rx_statistics_t, rx_datasuc) == 16, "S31 data offset");
_Static_assert(offsetof(esp_test_hw_rx_statistics_t, brx_err_agc) == 40, "S31 AGC offset");
_Static_assert(offsetof(esp_test_hw_rx_statistics_t, brx_err) == 42, "S31 BRX offset");
_Static_assert(offsetof(esp_test_hw_rx_statistics_t, nrx_err) == 44, "S31 NRX offset");
_Static_assert(MODEM_SYSCON_CLK_CONF1_REG == 0x20109c14, "S31 clock");
_Static_assert(MODEM_SYSCON_MODEM_RST_CONF_REG == 0x20109c10, "S31 reset");

typedef struct {
    bool attempted;
    bool called;
    bool pre_ok;
    bool post_ok;
    int64_t begin_us;
    int64_t end_us;
    unsigned before;
    unsigned after;
    uint32_t clk_pre, rst_pre, clk_post, rst_post;
    esp_err_t status;
    esp_test_hw_rx_statistics_t hw;
} observation_t;

static observation_t observation;
static struct {
    bool attempted, called, pre_ok, post_ok;
    unsigned before, after;
    int64_t begin_us, end_us;
    uint32_t clk_pre, rst_pre, clk_post, rst_post, word;
} bridge;

/* One aligned S31 BRX_ERR word load; experimental reference only. */
#define D78_BRX_WORD 0x20104314
_Static_assert((D78_BRX_WORD & 3) == 0, "aligned");
static __attribute__((noinline)) uint32_t read_brx_word(void)
{
    return REG_READ(D78_BRX_WORD);
}

static unsigned beacon_count(void)
{
    portENTER_CRITICAL(&counts_lock);
    unsigned count = rx.count[BEACON];
    portEXIT_CRITICAL(&counts_lock);
    return count;
}

static bool mac_guard(uint32_t *clock, uint32_t *reset)
{
    const uint32_t required = MODEM_SYSCON_CLK_WIFI_APB_EN |
        MODEM_SYSCON_CLK_WIFIMAC_EN;
    const uint32_t blocked = MODEM_SYSCON_RST_WIFIMAC | MODEM_SYSCON_RST_WIFIBB;
    if (!live_rf_active())
        return false;
    *clock = REG_READ(MODEM_SYSCON_CLK_CONF1_REG);
    *reset = REG_READ(MODEM_SYSCON_MODEM_RST_CONF_REG);
    return *clock != UINT32_MAX && *reset != UINT32_MAX &&
        (*clock & required) == required && !(*reset & blocked) &&
        live_rf_active();
}

static bool bridge_guard(uint32_t *clock, uint32_t *reset)
{
    return mac_guard(clock, reset) && *clock == 0x0038e7ff && *reset == 0;
}

static bool observe_bridge_once(void)
{
    if (bridge.attempted)
        return false;
    bridge.attempted = true;
    bridge.before = beacon_count();
    bridge.pre_ok = bridge_guard(&bridge.clk_pre, &bridge.rst_pre);
    bridge.begin_us = esp_timer_get_time();
    if (bridge.before == 1 && bridge.pre_ok &&
        bridge.begin_us < rx.deadline_us - 20000) {
        bridge.called = true;
        bridge.word = read_brx_word();
    }
    bridge.end_us = esp_timer_get_time();
    bridge.post_ok = bridge_guard(&bridge.clk_post, &bridge.rst_post);
    bridge.after = beacon_count();
    return bridge.called && bridge.pre_ok && bridge.post_ok &&
        bridge.before == 1 && bridge.after == 1 && bridge.word != UINT32_MAX &&
        bridge.end_us >= bridge.begin_us && bridge.end_us - bridge.begin_us <= 1000 &&
        bridge.end_us < rx.deadline_us - 20000;
}

static void observe_first(void)
{
    observation_t *s = &observation;
    if (bridge.attempted || s->attempted || beacon_count() != 1 ||
        esp_timer_get_time() >= rx.deadline_us - 20000)
        return;

    /* No explicit SDK statistics getter has preceded this isolated load. */
    if (!observe_bridge_once())
        return;

    s->attempted = true;
    s->before = beacon_count();
    s->pre_ok = bridge_guard(&s->clk_pre, &s->rst_pre);
    s->begin_us = esp_timer_get_time();
    if (s->before == 1 && s->pre_ok &&
        s->begin_us < rx.deadline_us - 20000 &&
        s->begin_us - bridge.end_us <= 1000) {
        s->called = true;
        s->status = esp_test_get_hw_rx_statistics(&s->hw);
    }
    s->end_us = esp_timer_get_time();
    s->post_ok = bridge_guard(&s->clk_post, &s->rst_post);
    s->after = beacon_count();
}

static void print_observations(void)
{
    const observation_t *s = &observation;
    const esp_test_hw_rx_statistics_t *hw = &s->hw;
    printf("D78BRX_SDK attempted=%u called=%u pre=%u post=%u status=%d "
           "begin_us=%" PRId64 " end_us=%" PRId64 " before=%u after=%u "
           "clk_pre=%08" PRIx32 " rst_pre=%08" PRIx32
           " clk_post=%08" PRIx32 " rst_post=%08" PRIx32
           " mpdu=%u end=%u data=%u agc=%u brx=%u nrx=%u\n",
           s->attempted, s->called, s->pre_ok, s->post_ok,
           s->status, s->begin_us, s->end_us, s->before, s->after,
           s->clk_pre, s->rst_pre, s->clk_post, s->rst_post,
           hw->rx_mpdu, hw->rx_end_cnt, hw->rx_datasuc, hw->brx_err_agc,
           hw->brx_err, hw->nrx_err);
    printf("D78BRX_RAW attempted=%u called=%u pre=%u post=%u "
           "begin_us=%" PRId64 " end_us=%" PRId64 " before=%u after=%u "
           "clk_pre=%08" PRIx32 " rst_pre=%08" PRIx32
           " clk_post=%08" PRIx32 " rst_post=%08" PRIx32
           " addr=20104314 word=%08" PRIx32 "\n",
           bridge.attempted, bridge.called, bridge.pre_ok, bridge.post_ok,
           bridge.begin_us, bridge.end_us, bridge.before, bridge.after,
           bridge.clk_pre, bridge.rst_pre, bridge.clk_post, bridge.rst_post,
           bridge.word);
    printf("D78BRX_BEACONS first=%" PRId64 " second=%" PRId64
           " third=%" PRId64 "\n", rx.beacon_us[0], rx.beacon_us[1],
           rx.beacon_us[2]);
}

void app_main(void)
{
    static snapshot_t samples[3];
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    cfg.nvs_enable = 0;
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_NULL));
    ESP_ERROR_CHECK(esp_wifi_start());

    const esp_err_t ps_set = esp_wifi_set_ps(WIFI_PS_NONE);
    wifi_ps_type_t ps = WIFI_PS_MIN_MODEM;
    const esp_err_t ps_get = esp_wifi_get_ps(&ps);
    const esp_err_t bw_set = esp_wifi_set_bandwidth(WIFI_IF_STA, WIFI_BW20);
    wifi_bandwidth_t bw = WIFI_BW40;
    const esp_err_t bw_get = esp_wifi_get_bandwidth(WIFI_IF_STA, &bw);

    const wifi_promiscuous_filter_t filter = { .filter_mask = WIFI_PROMIS_FILTER_MASK_MGMT };
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous_filter(&filter));
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous_rx_cb(receive));
    ESP_ERROR_CHECK(esp_wifi_set_channel(CHANNEL, WIFI_SECOND_CHAN_NONE));

    uint8_t primary = 0;
    wifi_second_chan_t second = WIFI_SECOND_CHAN_ABOVE;
    bool enabled = true;
    ESP_ERROR_CHECK(esp_wifi_get_channel(&primary, &second));
    ESP_ERROR_CHECK(esp_wifi_get_promiscuous(&enabled));
    if (primary != CHANNEL || second != WIFI_SECOND_CHAN_NONE || enabled ||
        (bw_get == ESP_OK && bw != WIFI_BW20)) {
        ESP_ERROR_CHECK(esp_wifi_stop());
        puts("D68C setup rejected by channel/bandwidth/promiscuous readback");
        return;
    }

    snapshot(&samples[0]);
    /* A partial PRE is evidence. The official SDK may still enable passive
     * reception safely, without this diagnostic forcing any power state. */

    const int64_t enable_begin = esp_timer_get_time();
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous(true));
    ESP_ERROR_CHECK(esp_wifi_get_promiscuous(&enabled));
    ESP_ERROR_CHECK(enabled ? ESP_OK : ESP_ERR_INVALID_STATE);
    ESP_ERROR_CHECK(esp_wifi_get_channel(&primary, &second));
    ESP_ERROR_CHECK(primary == CHANNEL && second == WIFI_SECOND_CHAN_NONE ?
                    ESP_OK : ESP_ERR_INVALID_STATE);
    snapshot(&samples[1]);

    portENTER_CRITICAL(&counts_lock);
    rx.begin_us = esp_timer_get_time();
    rx.deadline_us = rx.begin_us + WINDOW_US;
    rx.open = true;
    portEXIT_CRITICAL(&counts_lock);

    while (esp_timer_get_time() < rx.deadline_us) {
        observe_first();
        vTaskDelay(1);
    }

    snapshot(&samples[2]);
    portENTER_CRITICAL(&counts_lock);
    rx.open = false;
    portEXIT_CRITICAL(&counts_lock);
    const int64_t disable_begin = esp_timer_get_time();
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous(false));
    ESP_ERROR_CHECK(esp_wifi_get_promiscuous(&enabled));
    ESP_ERROR_CHECK(!enabled ? ESP_OK : ESP_ERR_INVALID_STATE);
    const int64_t disable_end = esp_timer_get_time();

    esp_chip_info_t chip;
    esp_chip_info(&chip);
    const esp_app_desc_t *app = esp_app_get_description();
    char elf_sha[65];
    esp_app_get_elf_sha256(elf_sha, sizeof(elf_sha));
    const char *phy = get_phy_version_str();
    const int xtal_hz = esp_clk_xtal_freq();
    ESP_ERROR_CHECK(esp_wifi_stop());

    printf("D68C idf=%s phy=%s chip_revision=%u xtal_hz=%d elf_sha256=%s "
           "primary=%u second=%d ps_set=%s ps_get=%s ps=%d bw_set=%s bw_get=%s bw=%d\n",
           app->idf_ver, phy ? phy : "unknown", (unsigned)chip.revision, xtal_hz,
           elf_sha, primary, second, esp_err_to_name(ps_set), esp_err_to_name(ps_get),
           ps, esp_err_to_name(bw_set), esp_err_to_name(bw_get), bw);
    print_snapshot("PRE", &samples[0]);
    print_snapshot("POST_RX", &samples[1]);
    print_snapshot("POST_WINDOW", &samples[2]);

    bool timing_ok = samples[0].end_us <= enable_begin &&
                     samples[1].begin_us >= enable_begin &&
                     samples[1].begin_us - enable_begin <= MAX_ENABLE_US &&
                     samples[1].end_us <= rx.begin_us &&
                     samples[2].begin_us >= rx.deadline_us &&
                     disable_end - samples[1].end_us <= MAX_WINDOW_US;
    bool vectors_ok = true;
    for (unsigned i = 0; i < 3; ++i) {
        timing_ok &= samples[i].end_us - samples[i].begin_us <= MAX_SNAPSHOT_US;
        vectors_ok &= samples[i].valid == FULL_VALID;
    }
    for (unsigned i = 0; i < rx.diag_count; ++i) {
        const rx_diag_t *d = &rx.diag[i];
        printf("D68C meta index=%u state=%u channel=%u second=%u sig_len=%u "
               "dump_len=%u fc=%u reject_mask=%02x\n",
               i, d->state, d->channel, d->second, d->sig_len, d->dump_len,
               d->fc, d->rejection);
    }
    print_observations();
    printf("D68C window_begin_us=%" PRId64 " window_end_us=%" PRId64
           " enable_begin_us=%" PRId64 " disable_begin_us=%" PRId64
           " disable_end_us=%" PRId64 " first_beacon_us=%" PRId64
           " last_beacon_us=%" PRId64 " bad_metadata=%u other_mgmt=%u beacons=%u "
           "saturated=%d timing_ok=%d vectors_ok=%d channel_ok=%d\n",
           rx.begin_us, rx.deadline_us, enable_begin, disable_begin, disable_end,
           rx.first_beacon_us, rx.last_beacon_us, rx.count[BAD_METADATA], rx.count[OTHER_MGMT],
           rx.count[BEACON], rx.saturated, timing_ok, vectors_ok,
           primary == CHANNEL && second == WIFI_SECOND_CHAN_NONE);
}
