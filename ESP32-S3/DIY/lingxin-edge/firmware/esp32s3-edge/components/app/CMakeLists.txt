idf_component_register(SRCS "lx_http.c" "lx_app.c"
                       INCLUDE_DIRS "include"
                       REQUIRES ui net proto esp_http_server esp_timer json)
