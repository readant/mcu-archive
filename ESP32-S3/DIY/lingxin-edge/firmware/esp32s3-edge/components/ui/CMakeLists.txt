idf_component_register(SRCS "lx_lcd.c"
                       INCLUDE_DIRS "include"
                       REQUIRES bsp jpeg esp_lcd driver
                       PRIV_REQUIRES esp_timer)
