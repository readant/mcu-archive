/**
 * @file    myiic.c
 * @brief   I2C0 主机总线实现（IDF v5.x 新 I2C 驱动）
 *
 * 说明：IDF v5.x 起 I2C 换成了「总线 + 设备」两级模型
 * （`i2c_new_master_bus()` 建总线，`i2c_master_bus_add_device()` 挂设备），
 * 与旧版的 `i2c_driver_install()` 不兼容。本工程用新模型。
 */

#include "myiic.h"

#include "esp_log.h"

static const char *TAG = "myiic";

i2c_master_bus_handle_t g_i2c_bus = NULL;

esp_err_t myiic_init(void)
{
    if (g_i2c_bus != NULL) {
        return ESP_OK;                      /* 幂等：重复调用直接返回 */
    }

    i2c_master_bus_config_t cfg = {
        .i2c_port    = MYIIC_PORT,
        .sda_io_num  = MYIIC_SDA_PIN,
        .scl_io_num  = MYIIC_SCL_PIN,
        .clk_source  = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags = {
            /* 板载已有上拉，但内部弱上拉开着的代价极小；
             * 若接线松脱，它能避免总线被拉在 0 上导致整个 I2C 卡死。 */
            .enable_internal_pullup = true,
        },
    };

    esp_err_t err = i2c_new_master_bus(&cfg, &g_i2c_bus);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "创建 I2C0 总线失败: %s", esp_err_to_name(err));
        g_i2c_bus = NULL;
        return err;
    }
    ESP_LOGI(TAG, "I2C0 就绪: SDA=%d SCL=%d %d Hz",
             (int)MYIIC_SDA_PIN, (int)MYIIC_SCL_PIN, MYIIC_SPEED_HZ);
    return ESP_OK;
}
