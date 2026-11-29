/* SPDX-License-Identifier: Apache-2.0 */
/* A CPU-only recording double, never the proprietary RF entry. */
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include "cal-abi-recording.h"

struct s31_recording s31_record;
static int requested_result;

void s31_record_reset(int result)
{
    memset(&s31_record, 0, sizeof(s31_record));
    requested_result = result;
}

int s31_calibration_recording_double(const esp_phy_init_data_t *init_data,
                                    esp_phy_calibration_data_t *cal_data,
                                    esp_phy_calibration_mode_t cal_mode)
{
    unsigned i;
    s31_record.calls++;
    s31_record.init = init_data;
    s31_record.cal = cal_data;
    s31_record.mode = cal_mode;
    s31_record.input_valid = true;
    s31_record.cal_zero_except_mac = true;
    for (i = 0; i < sizeof(init_data->params); i++)
        if (init_data->params[i] != (uint8_t)(i * 17u + 3u))
            s31_record.input_valid = false;
    for (i = 0; i < sizeof(cal_data->version); i++)
        if (cal_data->version[i])
            s31_record.cal_zero_except_mac = false;
    for (i = 0; i < sizeof(cal_data->opaque); i++) {
        if (cal_data->opaque[i])
            s31_record.cal_zero_except_mac = false;
        cal_data->opaque[i] = (uint8_t)(i ^ 0xa5);
    }
    return requested_result;
}
