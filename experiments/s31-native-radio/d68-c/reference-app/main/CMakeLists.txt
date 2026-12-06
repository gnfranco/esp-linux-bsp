idf_component_register(SRCS "reference.c" INCLUDE_DIRS "."
                       PRIV_REQUIRES esp_wifi esp_event esp_phy esp_timer
                                     esp_hw_support esp_app_format soc)
