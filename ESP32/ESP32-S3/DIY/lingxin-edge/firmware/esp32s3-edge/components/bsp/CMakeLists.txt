set(src_dirs
            MYSPI
            SPILCD
            MYIIC
            ES8388
            MYI2S)

set(include_dirs
            MYSPI
            SPILCD
            MYIIC
            ES8388
            MYI2S)

# driver      —— 旧聚合组件，SPILCD 的 GPIO/SPI 依赖
# esp_lcd     —— SPILCD 走 esp_lcd 面板接口
# esp_driver_i2c / esp_driver_i2s —— MYIIC 与 MYI2S（M3 新增）
set(requires
            driver
            esp_lcd
            esp_driver_i2c
            esp_driver_i2s)

idf_component_register(SRC_DIRS ${src_dirs} INCLUDE_DIRS ${include_dirs} REQUIRES ${requires})

component_compile_options(-ffast-math -O3 -Wno-error=format=-Wno-format)
