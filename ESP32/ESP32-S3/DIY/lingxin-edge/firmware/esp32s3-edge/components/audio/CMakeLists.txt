idf_component_register(SRCS "lx_audio_pack.c" "lx_audio_out.c"
                       INCLUDE_DIRS "include"
                       REQUIRES bsp esp_partition esp_timer
                       PRIV_REQUIRES freertos heap)
