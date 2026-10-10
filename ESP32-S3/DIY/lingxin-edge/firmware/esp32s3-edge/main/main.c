/**
 * @file    main.c
 * @brief   Lingxin Edge · M1 入口
 *
 * 启动顺序：NVS → 显示 → WiFi → HTTP
 * 与 P0 的 Arduino 基线保持一致的行为：上电后屏上显示 IP，等待 PC 推帧。
 */

#include <stdio.h>
#include <string.h>
#include "esp_log.h"
#include "esp_system.h"
#include "esp_heap_caps.h"
#include "nvs_flash.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "lx_lcd.h"
#include "lx_wifi.h"
#include "lx_http.h"

static const char *TAG = "main";

static void show_boot_screen(void)
{
    lx_lcd_fill(0, 0, LX_LCD_WIDTH, LX_LCD_HEIGHT, LX_BLACK);
    lx_lcd_text(12, 12, "Lingxin Edge", LX_CYAN);
    lx_lcd_text(12, 32, "M1  idf bring-up", LX_GRAY);
    lx_lcd_text(12, 60, "nvs   ok", LX_GREEN);
}

void app_main(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ESP_ERROR_CHECK(nvs_flash_init());
    }
    ESP_LOGI(TAG, "=== Lingxin Edge M1 ===");

    ESP_ERROR_CHECK(lx_lcd_init());
    show_boot_screen();

    ESP_ERROR_CHECK(lx_wifi_start());
    lx_lcd_text(12, 78, "wifi  connecting...", LX_YELLOW);

    if (lx_wifi_wait_connected(30000) == ESP_OK) {
        char ip[16];
        lx_wifi_get_ip_str(ip, sizeof(ip));
        lx_lcd_text(12, 78, "wifi  ok", LX_GREEN);
        lx_lcd_text(12, 98, ip, LX_WHITE);
        ESP_LOGI(TAG, "IP = %s", ip);
    } else {
        lx_lcd_text(12, 78, "wifi  FAIL", LX_RED);
        ESP_LOGE(TAG, "30 秒内未连上热点；将以后台重连方式继续");
    }

    ESP_ERROR_CHECK(lx_http_start());
    lx_lcd_text(12, 126, "http  :80 ready", LX_GREEN);
    lx_lcd_text(12, 154, "waiting for frame", LX_GRAY);

    uint32_t last_frames = 0;
    while (1) {
        vTaskDelay(pdMS_TO_TICKS(10000));
        uint32_t f = lx_http_frame_count();
        ESP_LOGI(TAG, "heap=%u  psram=%u  frames=%u(%+d)  last=%ums",
                 (unsigned)esp_get_free_heap_size(),
                 (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
                 (unsigned)f, (int)(f - last_frames),
                 (unsigned)lx_http_last_decode_ms());
        last_frames = f;
    }
}
