idf_component_register(SRCS "oracle.c" INCLUDE_DIRS "." PRIV_REQUIRES esp_phy esp_timer soc)
idf_build_set_property(LINK_OPTIONS "-Wl,--wrap=register_chipv7_phy" APPEND)
idf_build_set_property(LINK_OPTIONS "-Wl,--wrap=phy_bias_reg_set" APPEND)
