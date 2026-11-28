#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify the pinned ESP32-S31 Wi-Fi resource source evidence offline."""

import argparse
import hashlib
import re
import sys
from pathlib import Path


# Paths are relative to --home, including when verifying a private copy.
PINS = {
    "modem": ("deps/s31-research/wifi-first-20261127/phy-init-sources/components/esp_hw_support/modem/port/esp32s31/modem_clock_impl.c",
              "df503a8ff1595cc36eb8d251b0a74f716ec259604f31c198efa1524b69bce8ba"),
    "caps": ("deps/s31-research/wifi-first-20261127/phy-init-sources/components/esp_rom/esp32s31/esp_rom_caps.h",
             "f8e76aa4a5e0ed6cbca92aa8dec348e18cddc75898446366e84da2651dcd6e35"),
    "layout": ("deps/s31-research/wifi-first-20261127/phy-init-sources/components/esp_rom/esp32s31/include/esp32s31/rom/rom_layout.h",
               "0052e805f31b4ff955c4c500e71c01e6842c7ef7b0e9c25a4b1df23dd16ce1d1"),
    "data_header": ("deps/s31-research/wifi-first-20261127/phy-init-sources/components/esp_phy/esp32s31/include/phy_init_data.h",
                    "0af584fae38e095c7c55902675bf90be8dc54ab1c0f060c61ebef287526be572"),
    "phy_deps": ("deps/s31-research/wifi-first-20261127/phy-init-sources/components/esp_phy/esp32s31/include/phy_init_deps.h",
                 "77191114c56a6657c7779d195ddc5657e7496531cc34faf4454345e2ad03caea"),
    "data": ("deps/s31-research/wifi-first-20261127/phy-init-sources/components/esp_phy/esp32s31/phy_init_data.c",
             "03176e75102562df905e7ec342860ddd120443c2bff043f06d66faef4285b217"),
    "phy": ("deps/s31-research/wifi-first-20261127/nonrom-sources/components/esp_phy/src/phy_init.c",
            "8743914fc5303075f04a926f4fe64465c9fdb4d903800594d620e1536bde901d"),
    "adapter": ("deps/s31-research/radio-demand-20261127/components/esp_wifi/esp32s31/esp_adapter.c",
                "bde5aa0d103b70dacbd9348b5d440fe14f54b4ccc0bc02a92a1d7b42fc750682"),
    "dtsi": ("projects/linux-s31/arch/riscv/boot/dts/espressif/esp32s31.dtsi",
             "b6921742079dc01c4d4619cd7d70f858df30a65ae5d255c7fc66012a47a384e2"),
}

# Match in order inside the named C function or the entire pinned file.
CHECKS = (
    ("adapter", None, ("._phy_disable = esp_phy_disable_wrapper", "._phy_enable = esp_phy_enable_wrapper",
                       "._wifi_reset_mac = wifi_reset_mac_wrapper", "._wifi_clock_enable = wifi_clock_enable_wrapper",
                       "._wifi_clock_disable = wifi_clock_disable_wrapper")),
    ("adapter", "wifi_clock_enable_wrapper", ("wifi_module_enable();",)),
    ("adapter", "wifi_clock_disable_wrapper", ("wifi_module_disable();",)),
    ("adapter", "wifi_reset_mac_wrapper", ("modem_clock_module_mac_reset(PERIPH_WIFI_MODULE);",)),
    ("adapter", "esp_phy_enable_wrapper", ("esp_phy_enable(PHY_MODEM_WIFI);", "phy_wifi_enable_set(1);", "set_bb_wdg(")),
    ("adapter", "esp_phy_disable_wrapper", ("phy_wifi_enable_set(0);", "esp_phy_disable(PHY_MODEM_WIFI);")),
    ("phy", "esp_wifi_bt_power_domain_on", ("#if SOC_PM_SUPPORT_MODEM_PD || SOC_PM_SUPPORT_WIFI_PD",
                                           "#if SOC_PM_MODEM_PD_BY_SW", "s_wifi_bt_pd_controller.count++ == 0",
                                           "RTC_CNTL_WIFI_FORCE_PD", "esp_rom_delay_us(10);",
                                           "wifi_bt_common_module_enable();",
                                           "SET_PERI_REG_MASK(SYSCON_WIFI_RST_EN_REG, MODEM_RESET_FIELD_WHEN_PU);",
                                           "CLEAR_PERI_REG_MASK(SYSCON_WIFI_RST_EN_REG, MODEM_RESET_FIELD_WHEN_PU);",
                                           "RTC_CNTL_WIFI_FORCE_ISO", "wifi_bt_common_module_disable();")),
    ("phy", "esp_wifi_bt_power_domain_off", ("--s_wifi_bt_pd_controller.count == 0",
                                            "RTC_CNTL_WIFI_FORCE_ISO", "RTC_CNTL_WIFI_FORCE_PD")),
    ("phy", None, ('alias("esp_wifi_bt_power_domain_on")', 'alias("esp_wifi_bt_power_domain_off")')),
    ("phy", "esp_phy_common_clock_enable", ("wifi_bt_common_module_enable();",)),
    ("phy", "esp_phy_common_clock_disable", ("wifi_bt_common_module_disable();",)),
    ("phy", "esp_phy_enable", ("_lock_acquire(&s_phy_access_lock);", "phy_get_modem_flag() == 0",
                              "esp_phy_common_clock_enable();", "phy_module_enable();",
                              "assert(phy_module_has_clock_bits(PHY_INIT_MODEM_CLOCK_REQUIRED_BITS));",
                              "esp_phy_load_cal_and_init();", "phy_wakeup_init();", "phy_module_disable();",
                              "phy_set_modem_flag(modem);")),
    ("phy", "esp_phy_disable", ("saved_modem = phy_get_modem_flag();", "phy_clr_modem_flag(modem);",
                               "saved_modem == modem", "phy_close_rf();", "phy_wait_freq_hw_hop_done();",
                               "esp_phy_common_clock_disable();")),
    ("phy", "esp_phy_load_cal_and_init", ("esp_phy_get_init_data();", "esp_phy_load_cal_data_from_nvs(cal_data);",
                                         "register_chipv7_phy(init_data, cal_data, calibration_mode);")),
    ("phy_deps", None, ("#define PHY_INIT_MODEM_CLOCK_REQUIRED_BITS",)),
    ("data", None, ("phy_init_magic_pre[]", "const esp_phy_init_data_t phy_init_data", "phy_init_magic_post[]")),
    ("modem", None, ("#define WIFI_CLOCK_DEPS ( MODEM_CLOCKS( WIFI_MAC, WIFI_APB, WIFI_BB, WIFI_BB_44M, "
                     "COEXIST, WIFI_BB_80X1, SOC_PLL_SOURCE_CG ) )",
                     "#define BLE_CLOCK_DEPS ( MODEM_CLOCKS( BLE_MAC, BT_I154_COMMON_BB, ETM, COEXIST, "
                     "WIFI_BB_80X1, SOC_PLL_SOURCE_CG, BT_APB, BT_PERIPHERAL ) )",
                     "#define IEEE802154_CLOCK_DEPS ( MODEM_CLOCKS( 802154_MAC, BT_I154_COMMON_BB, ETM, "
                     "COEXIST, WIFI_BB_80X1, SOC_PLL_SOURCE_CG, BT_APB ) )",
                     "#define COEXIST_CLOCK_DEPS ( MODEM_CLOCKS( COEXIST, SOC_PLL_SOURCE_CG ) )",
                     "#define I2C_ANA_MST_CLOCK_DEPS ( MODEM_CLOCKS( I2C_MASTER ) )",
                     "#define PHY_CLOCK_DEPS ( MODEM_CLOCKS( MODEM_ADC_COMMON_FE, MODEM_PRIVATE_FE, "
                     "SOC_PLL_SOURCE_CG ) | I2C_ANA_MST_CLOCK_DEPS )",
                     "#define PHY_CALIBRATION_WIFI_CLOCK_DEPS ( MODEM_CLOCKS( WIFI_APB, WIFI_BB, WIFI_BB_44M, "
                     "WIFI_BB_80X1, SOC_PLL_SOURCE_CG ) )",
                     "#define PHY_CALIBRATION_BT_I154_CLOCK_DEPS ( MODEM_CLOCKS( WIFI_APB, WIFI_BB_44M, "
                     "BT_I154_COMMON_BB, SOC_PLL_SOURCE_CG, BT_APB ) )",
                     "#define PHY_CALIBRATION_CLOCK_DEPS ( PHY_CALIBRATION_WIFI_CLOCK_DEPS | "
                     "PHY_CALIBRATION_BT_I154_CLOCK_DEPS )")),
    ("modem", "modem_clock_get_module_deps", ("PERIPH_PHY_MODULE: deps = PHY_CLOCK_DEPS;",
                                              "PERIPH_WIFI_MODULE: deps = WIFI_CLOCK_DEPS;",
                                              "PERIPH_PHY_CALIBRATION_MODULE: deps = PHY_CALIBRATION_CLOCK_DEPS;")),
    ("modem", "modem_clock_wifi_bb_configure", ("enable || !(ctx->modem_status & MODEM_STATUS_WIFI_INITED)",
                                               "if (enable)", "modem_syscon_ll_reset_wifibb(",
                                               "modem_syscon_ll_clk_wifibb_configure(")),
    ("modem", "modem_clock_configure_impl", ("&ctx->dev->refs[dev_id].count", "&ctx->dev->refs[dev_id].flags")),
    ("modem", "modem_clock_device_context", ("REFS_FL_WITH_REFCNT",
                                             "dev.refs[MODEM_CLOCK_I2C_MASTER].flags &= ~REFS_FL_WITH_REFCNT;")),
    ("dtsi", None, ('clk: clock-controller { compatible = "esp,esp32s31-clk";', "esp,cnnt-sys = <&cnnt_sys>;",
                    'rst: reset-controller { compatible = "esp,esp32s31-reset";', "esp,cnnt-sys = <&cnnt_sys>;")),
)


def check_source(source, function, fragments):
    source = re.sub(r"/\*.*?\*/|//[^\n]*", " ", source, flags=re.S)
    if function:
        # Top-level C function closing braces in the pinned sources start in column one.
        match = re.search(rf"\b{function}\([^\n]*\)[ \t]*\n\{{(.*?)^\}}", source, re.M | re.S)
        if match is None:
            raise ValueError(f"function definition missing: {function}")
        source = match[1]
    remaining = " ".join(source.split())
    for fragment in fragments:
        _, found, remaining = remaining.partition(fragment)
        if not found:
            raise ValueError(f"{function or 'file'}: missing or out of order: {fragment}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home(), help="root of the pinned input tree")
    args = parser.parse_args()

    sources = {}
    failed = False
    for name, (relative, expected) in PINS.items():
        path = args.home / relative
        try:
            data = path.read_bytes()
            actual = hashlib.sha256(data).hexdigest()
            if actual != expected:
                raise ValueError(f"SHA-256 expected {expected}, got {actual}")
            sources[name] = data.decode("utf-8")
        except (OSError, ValueError) as error:
            print(f"FAIL {path}: {error}", file=sys.stderr)
            failed = True
    if failed:
        return 1

    for name, function, fragments in CHECKS:
        try:
            check_source(sources[name], function, fragments)
        except ValueError as error:
            print(f"FAIL {PINS[name][0]}: {error}", file=sys.stderr)
            failed = True
    if failed:
        return 1

    print(f"PASS static evidence: {len(PINS)} exact SHA-256 pins, {len(CHECKS)} source checks")
    print("Partial resource paths only. EXECUTION_ALLOWED=false.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
