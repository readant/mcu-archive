idf_component_register(SRCS "lx_wifi.c" "lx_identity.c" "lx_state.c" "lx_mqtt.c"
                       INCLUDE_DIRS "include"
                       REQUIRES esp_wifi esp_netif esp_event mqtt proto
                                nvs_flash esp_hw_support efuse
                       PRIV_REQUIRES esp_timer)
