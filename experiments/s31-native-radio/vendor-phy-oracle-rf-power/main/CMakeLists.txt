idf_component_register(SRCS "oracle.c" INCLUDE_DIRS "." PRIV_REQUIRES esp_phy esp_timer soc esp_wifi esp_event esp_netif)
idf_build_set_property(LINK_OPTIONS "-Wl,--wrap=register_chipv7_phy" APPEND)
idf_build_set_property(LINK_OPTIONS "-Wl,--wrap=phy_bias_reg_set" APPEND)

idf_build_set_property(LINK_OPTIONS "-Wl,--wrap=phy_open_i2c_xpd_new" APPEND)
