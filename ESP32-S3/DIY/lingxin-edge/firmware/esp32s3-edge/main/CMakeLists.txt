idf_component_register(SRCS "main.c"
                       INCLUDE_DIRS "."
                       REQUIRES bsp ui net app proto
                       PRIV_REQUIRES nvs_flash)
