/**
 * @file    main.c
 * @brief   Lingxin Edge · M2 入口
 *
 * 启动顺序：NVS → 显示 → WiFi → **身份 + MQTT（lx_app）** → HTTP
 *
 * 与 M1 的差别：M1 只有"收帧 → 解码 → 刷屏"这条单向链路；
 * M2 在其前面加了一层"设备身份 + MQTT 总线"，设备从此有 ID、有状态、有双向通道。
 * HTTP 保留为**引导通道**（配网 / 大文件 / 调试），业务主干走 MQTT。
 */

#include <stdio.h>
#include <string.h>
#include "esp_log.h"
#include "esp_system.h"
#include "esp_heap_caps.h"
#include "nvs_flash.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "lx_app.h"
#include "lx_http.h"
#include "lx_identity.h"
#include "lx_lcd.h"
#include "lx_mqtt.h"
#include "lx_state.h"
#include "lx_wifi.h"

static const char *TAG = "main";

static void show_boot_screen(void)
{
    lx_lcd_fill(0, 0, LX_LCD_WIDTH, LX_LCD_HEIGHT, LX_BLACK);
    lx_lcd_text(12, 12, "Lingxin Edge", LX_CYAN);
    lx_lcd_text(12, 32, "M2  identity + mqtt", LX_GRAY);
    lx_lcd_text(12, 60, "nvs   ok", LX_GREEN);
    /* chip_id 是设备唯一的、硬件决定的身份，开机先亮出来便于排查 */
    lx_lcd_text(12, 88, "chip", LX_GRAY);
    lx_lcd_text(58, 88, lx_identity_chip_id(), LX_WHITE);
}

void app_main(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ESP_ERROR_CHECK(nvs_flash_init());
    }
    ESP_LOGI(TAG, "=== Lingxin Edge M2 ===");

    ESP_ERROR_CHECK(lx_lcd_init());
    ESP_ERROR_CHECK(lx_identity_init());     /* 只读 eFuse + 缓存 chip_id，不依赖 WiFi */
    show_boot_screen();

    ESP_ERROR_CHECK(lx_wifi_start());
    lx_lcd_text(12, 116, "wifi  connecting...", LX_YELLOW);

    if (lx_wifi_wait_connected(30000) == ESP_OK) {
        char ip[16];
        lx_wifi_get_ip_str(ip, sizeof(ip));
        lx_lcd_text(12, 116, "wifi  ok", LX_GREEN);
        lx_lcd_text(12, 136, ip, LX_WHITE);
        ESP_LOGI(TAG, "IP = %s", ip);
    } else {
        lx_lcd_text(12, 116, "wifi  FAIL", LX_RED);
        ESP_LOGE(TAG, "30 秒内未连上热点；MQTT 会随 WiFi 恢复自动连上");
    }

    /* 身份判定 + MQTT（内部含注册/换身份/心跳的完整流程） */
    ESP_ERROR_CHECK(lx_app_start());

    ESP_ERROR_CHECK(lx_http_start());
    lx_lcd_text(12, 164, "http  :80 ready", LX_GREEN);
    lx_lcd_text(12, 184, "waiting for frame", LX_GRAY);

    uint32_t last_frames = 0;
    while (1) {
        vTaskDelay(pdMS_TO_TICKS(10000));
        uint32_t f = lx_http_frame_count();
        ESP_LOGI(TAG, "state=%s dev=%s mqtt=%s(%u) heap=%u psram=%u "
                      "frames=%u(%+d) last=%ums sign=%u rx=%u bad=%u",
                 lx_state_str(lx_state_get()),
                 (lx_app_device_id()[0] != '\0') ? lx_app_device_id() : "(unreg)",
                 lx_mqtt_connected() ? "up" : "down",
                 (unsigned)lx_mqtt_connect_count(),
                 (unsigned)esp_get_free_heap_size(),
                 (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
                 (unsigned)f, (int)(f - last_frames),
                 (unsigned)lx_http_last_decode_ms(),
                 (unsigned)lx_app_sign_count(),
                 (unsigned)lx_mqtt_rx_count(),
                 (unsigned)lx_mqtt_bad_msg_count());
        last_frames = f;
    }
}
