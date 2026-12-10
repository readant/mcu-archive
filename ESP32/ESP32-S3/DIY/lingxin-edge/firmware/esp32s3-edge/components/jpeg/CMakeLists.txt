# 从 esp32-camera 的 conversions/ 复制而来（Espressif 官方，Apache-2.0）。
#
# ESP32-S3 的 ROM 内已带 tjpgd，因此本组件只保留 esp_jpg_decode.c 这一层封装，
# 不编译 tjpgd.c —— 见 esp_jpg_decode.c 中的 CONFIG_IDF_TARGET_ESP32S3 分支。
#
# ⚠️ ROM 版 tjpgd 的 JD_FORMAT 为 0，即输出 **RGB888**（每像素 3 字节）。
#    上层（components/ui/lx_lcd.c）按此约定做 RGB888 → RGB565 转换。
idf_component_register(SRCS "esp_jpg_decode.c"
                       INCLUDE_DIRS "include"
                       REQUIRES esp_rom)
