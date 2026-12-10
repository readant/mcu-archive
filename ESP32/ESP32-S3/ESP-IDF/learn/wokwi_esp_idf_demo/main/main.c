/*
 * wokwi_esp_idf_demo —— ESP-IDF + Wokwi 联合仿真最小工程
 *
 * 这个工程只做三件事，够验证整条链路：
 *   1. 串口输出（证明固件跑起来了，Wokwi 的串口监视器能看到）
 *   2. GPIO 输出——LED 闪烁（ESP32-S3 的 GPIO4）
 *   3. GPIO 输入——按键切换闪烁速度（GPIO5，内部上拉，按下接 GND）
 *
 * diagram.json 里的接线必须和这里的 GPIO 号一致，否则仿真里按不出反应。
 */

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_timer.h"

static const char *TAG = "demo";

#define LED_GPIO    GPIO_NUM_4     /* 与 diagram.json 的 esp:4 对应 */
#define BTN_GPIO    GPIO_NUM_5     /* 与 diagram.json 的 esp:5 对应 */

#define PERIOD_SLOW_MS  500
#define PERIOD_FAST_MS  150
#define TICK_MS         20

void app_main(void)
{
    /* LED：推挽输出 */
    gpio_config_t led_cfg = {
        .pin_bit_mask = (1ULL << LED_GPIO),
        .mode         = GPIO_MODE_OUTPUT,
        .pull_up_en   = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type    = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&led_cfg));

    /* 按键：输入 + 内部上拉，按下为低电平 */
    gpio_config_t btn_cfg = {
        .pin_bit_mask = (1ULL << BTN_GPIO),
        .mode         = GPIO_MODE_INPUT,
        .pull_up_en   = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type    = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&btn_cfg));

    ESP_LOGI(TAG, "===== ESP-IDF + Wokwi 联合仿真演示 =====");
    ESP_LOGI(TAG, "ESP-IDF 版本 %s，编译于 %s %s", IDF_VER, __DATE__, __TIME__);
    ESP_LOGI(TAG, "LED=GPIO%d，按键=GPIO%d，初始周期 %d ms",
             (int)LED_GPIO, (int)BTN_GPIO, PERIOD_SLOW_MS);
    ESP_LOGI(TAG, "在仿真里点一下按钮，闪烁间隔会在 500ms / 150ms 之间切换");

    int period_ms = PERIOD_SLOW_MS;
    int elapsed   = 0;
    int level     = 0;
    int prev_btn  = 1;
    int toggle    = 0;

    gpio_set_level(LED_GPIO, level);

    while (1) {
        vTaskDelay(pdMS_TO_TICKS(TICK_MS));
        elapsed += TICK_MS;

        /* 到点了就翻转 LED */
        if (elapsed >= period_ms) {
            elapsed = 0;
            level = !level;
            gpio_set_level(LED_GPIO, level);

            toggle++;
            /* 每 10 次打印一行，避免刷屏 */
            if (toggle % 10 == 0) {
                ESP_LOGI(TAG, "已翻转 %d 次，当前周期 %d ms，运行 %lld s",
                         toggle, period_ms, (long long)(esp_timer_get_time() / 1000000LL));
            }
        }

        /* 按键：检测下降沿（高 -> 低），并做 200ms 软件消抖 */
        int btn = gpio_get_level(BTN_GPIO);
        if (prev_btn == 1 && btn == 0) {
            static int64_t last_ms = 0;
            int64_t now_ms = esp_timer_get_time() / 1000;
            if (now_ms - last_ms > 200) {
                last_ms   = now_ms;
                period_ms = (period_ms == PERIOD_SLOW_MS) ? PERIOD_FAST_MS : PERIOD_SLOW_MS;
                elapsed   = 0;
                ESP_LOGI(TAG, "按键按下：周期切换为 %d ms", period_ms);
            }
        }
        prev_btn = btn;
    }
}