/* SPDX-License-Identifier: Apache-2.0 */
/* CPU-only preflight. No register_chipv7_phy invocation or RF access. */
#define _GNU_SOURCE
#include <assert.h>
#include <sched.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdalign.h>
#include "esp_phy_init.h"
#include "cal-abi-recording.h"

_Static_assert(sizeof(esp_phy_init_data_t) == 128, "init ABI");
_Static_assert(sizeof(esp_phy_calibration_data_t) == 1904, "cal ABI");
_Static_assert(offsetof(esp_phy_calibration_data_t, version) == 0, "version ABI");
_Static_assert(offsetof(esp_phy_calibration_data_t, mac) == 4, "MAC ABI");
_Static_assert(offsetof(esp_phy_calibration_data_t, opaque) == 10, "opaque ABI");
_Static_assert(sizeof(esp_phy_calibration_mode_t) == 4, "mode ABI");
_Static_assert(PHY_RF_CAL_FULL == 2, "full calibration ABI");

struct guarded_cal {
    alignas(16) uint8_t before[16];
    alignas(16) esp_phy_calibration_data_t data;
    uint8_t after[16];
};
_Static_assert(offsetof(struct guarded_cal, data) == 16, "pre guard");
_Static_assert(offsetof(struct guarded_cal, after) == 1920, "post guard");

static int prepare(struct guarded_cal *cal, const uint8_t mac[6])
{
    unsigned i;
    uint8_t any = 0;
    for (i = 0; i < 6; i++)
        any |= mac[i];
    if (!any || (mac[0] & 3))
        return 0; /* Require unicast globally administered factory candidate. */
    memset(cal->before, 0x5a, sizeof(cal->before));
    memset(&cal->data, 0, sizeof(cal->data));
    memset(cal->after, 0xa5, sizeof(cal->after));
    memcpy(cal->data.mac, mac, 6);
    return 1;
}

static int intact(const struct guarded_cal *cal)
{
    unsigned i;
    for (i = 0; i < 16; i++)
        if (cal->before[i] != 0x5a || cal->after[i] != 0xa5)
            return 0;
    return 1;
}

static void test_storage(void)
{
    /* Synthetic fixture only, not a MAC for real hardware/RF operation. */
    const uint8_t good[6] = {0x10,1,2,3,4,5};
    const uint8_t bad[][6] = {{0}, {1,1,2,3,4,5}, {2,1,2,3,4,5},
                              {255,255,255,255,255,255}};
    struct guarded_cal c, snapshot;
    unsigned i;
    assert(prepare(&c, good));
    assert(((uintptr_t)&c.data & 15) == 0);
    assert(intact(&c));
    assert(!memcmp(c.data.mac, good, 6));
    for (i = 0; i < sizeof(c.data.version); i++)
        assert(!c.data.version[i]);
    for (i = 0; i < sizeof(c.data.opaque); i++)
        assert(!c.data.opaque[i]);
    memcpy(&snapshot, &c, sizeof(c));
    for (i = 0; i < sizeof(bad)/sizeof(bad[0]); i++) {
        assert(!prepare(&c, bad[i]));
        assert(!memcmp(&c, &snapshot, sizeof(c)));
    }
    for (i = 0; i < 16; i++) {
        c.before[i] ^= 1;
        assert(!intact(&c));
        c.before[i] ^= 1;
        c.after[i] ^= 1;
        assert(!intact(&c));
        c.after[i] ^= 1;
    }
    assert(intact(&c));
    puts("PHY_CAL_STORAGE_PASS bytes=1904 align=16 negative=36");
}

static void test_call_abi(void)
{
    const uint8_t mac[6] = {0x10,1,2,3,4,5};
    alignas(16) esp_phy_init_data_t input;
    esp_phy_init_data_t snapshot;
    struct guarded_cal c;
    const int results[] = {0, 1, -7, 42};
    unsigned i, j;
    for (i = 0; i < sizeof(input.params); i++)
        input.params[i] = (uint8_t)(i * 17u + 3u);
    memcpy(&snapshot, &input, sizeof(input));
    for (i = 0; i < sizeof(results)/sizeof(results[0]); i++) {
        assert(prepare(&c, mac));
        s31_record_reset(results[i]);
        int raw = s31_calibration_recording_double(&input, &c.data, PHY_RF_CAL_FULL);
        assert(raw == results[i]);
        assert(s31_record.calls == 1 && s31_record.init == &input &&
               s31_record.cal == &c.data && s31_record.mode == PHY_RF_CAL_FULL);
        assert(s31_record.input_valid && s31_record.cal_zero_except_mac);
        assert(!memcmp(&input, &snapshot, sizeof(input)));
        assert(intact(&c));
        assert(!memcmp(c.data.mac, mac, 6));
        for (j = 0; j < sizeof(c.data.opaque); j++)
            assert(c.data.opaque[j] == (uint8_t)(j ^ 0xa5));
    }
    puts("PHY_CAL_CALL_DOUBLE_PASS raw_results=4");
}

#ifdef S31_ACTUAL_VERSION_LEAF
extern uint32_t phy_get_rf_cal_version(void);
#endif
int main(int argc, char **argv)
{
    if (argc == 2) {
        cpu_set_t cpus;
        int cpu;
        if (strcmp(argv[1], "0") && strcmp(argv[1], "1"))
            return 2;
        cpu = argv[1][0] - '0';
        CPU_ZERO(&cpus);
        CPU_SET(cpu, &cpus);
        if (sched_setaffinity(0, sizeof(cpus), &cpus) || sched_getcpu() != cpu)
            return 3;
        printf("PHY_CAL_CPU_AFFINITY_PASS cpu=%d\n", cpu);
    } else if (argc != 1) {
        return 2;
    }
    test_storage();
    test_call_abi();
#ifdef S31_ACTUAL_VERSION_LEAF
    uint32_t version = phy_get_rf_cal_version();
    if (version != 102)
        return 1;
    printf("PHY_CAL_VERSION_LEAF_PASS version=%u\n", (unsigned)version);
#endif
    puts("S31_PHY_CAL_ABI_PREFLIGHT_PASS");
    return 0;
}
