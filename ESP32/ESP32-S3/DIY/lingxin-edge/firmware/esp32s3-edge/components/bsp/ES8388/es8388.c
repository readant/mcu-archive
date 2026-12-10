/**
 * @file    es8388.c
 * @brief   ES8388 驱动实现（寄存器序列依据正点原子官方 30_music 例程）
 */

#include "es8388.h"

#include <stddef.h>
#include <string.h>

#include "esp_check.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "myiic.h"

static const char *TAG = "es8388";

/* I2C 设备句柄（挂在 myiic 建立的总线上） */
static i2c_master_dev_handle_t s_dev = NULL;

esp_err_t es8388_write_reg(uint8_t reg, uint8_t val)
{
    if (s_dev == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    uint8_t buf[2] = { reg, val };
    /* 官方例程此处是 `do { ... } while (ret != ESP_OK)` 无限重试。
     * 那在 I2C 断线时会直接死循环，把整个任务卡住——本驱动改为单次写入。 */
    return i2c_master_transmit(s_dev, buf, sizeof(buf), 1000);
}

esp_err_t es8388_read_reg(uint8_t reg, uint8_t *out)
{
    if (s_dev == NULL || out == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    return i2c_master_transmit_receive(s_dev, &reg, 1, out, 1, 1000);
}

esp_err_t es8388_set_volume(uint8_t vol)
{
    if (vol > ES8388_VOL_MAX) {
        vol = ES8388_VOL_MAX;
    }
    /* 0x2E/0x2F = 耳机左右声道；0x30/0x31 = 喇叭左右声道 */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x2E, vol), TAG, "hp vol L");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x2F, vol), TAG, "hp vol R");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x30, vol), TAG, "spk vol L");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x31, vol), TAG, "spk vol R");
    return ESP_OK;
}

esp_err_t es8388_init(void)
{
    if (s_dev == NULL) {
        ESP_RETURN_ON_ERROR(myiic_init(), TAG, "i2c bus");

        i2c_device_config_t dev_cfg = {
            .dev_addr_length = I2C_ADDR_BIT_LEN_7,
            .scl_speed_hz    = MYIIC_SPEED_HZ,
            .device_address  = ES8388_I2C_ADDR,
        };
        ESP_RETURN_ON_ERROR(i2c_master_bus_add_device(g_i2c_bus, &dev_cfg, &s_dev),
                            TAG, "add es8388 to i2c bus");
    }

    /* ---------------- 官方初始化序列（逐字节照抄，勿"优化"） ----------------
     * 这些值不是可以按位推理解释的——ES8388 的寄存器手册对位定义语焉不详，
     * 而该序列是正点原子在实机上验证能出声的组合。改任何一条都可能变成静音。 */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x00, 0x80), TAG, "soft reset");   /* 软复位 */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x00, 0x00), TAG, "exit reset");
    vTaskDelay(pdMS_TO_TICKS(200));                                        /* 等复位完成 */

    ESP_RETURN_ON_ERROR(es8388_write_reg(0x01, 0x58), TAG, "ctrl1");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x01, 0x50), TAG, "ctrl1");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x02, 0xF3), TAG, "pwr mgmt");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x02, 0xF0), TAG, "pwr mgmt");

    ESP_RETURN_ON_ERROR(es8388_write_reg(0x03, 0x09), TAG, "adc pwr");     /* 麦克风偏置关闭 */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x00, 0x06), TAG, "chip ctrl");   /* 参考 500K 驱动 */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x04, 0x00), TAG, "dac pwr");     /* 先关闭，稍后打开 */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x08, 0x00), TAG, "mclk div");    /* MCLK 不分频 */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x2B, 0x80), TAG, "dac ctrl");    /* DACLRC=ADCLRC */

    ESP_RETURN_ON_ERROR(es8388_write_reg(0x09, 0x88), TAG, "adc pga");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x0C, 0x4C), TAG, "adc data sel");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x0D, 0x02), TAG, "adc cfg");     /* MCLK/fs=256 */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x10, 0x00), TAG, "adc vol L");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x11, 0x00), TAG, "adc vol R");

    ESP_RETURN_ON_ERROR(es8388_write_reg(0x17, 0x18), TAG, "dac 16bit");   /* DAC 数据 16bit */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x18, 0x02), TAG, "dac cfg");     /* MCLK/fs=256 */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x1A, 0x00), TAG, "dac vol L");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x1B, 0x00), TAG, "dac vol R");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x27, 0xB8), TAG, "mix L");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x2A, 0xB8), TAG, "mix R");
    vTaskDelay(pdMS_TO_TICKS(100));

    /* ---------------- 输出使能 ----------------
     * 以下三条对应官方 wavplay.c 里"播放前配置"的部分（该文件每次播放都会调用）：
     *   es8388_adda_cfg(1,0)   → 0x02 = 0x0A
     *   es8388_output_cfg(1,1) → 0x04 = 0x3C  （LOUT1+ROUT1+LOUT2+ROUT2 全开）
     * 官方把它们放在 es8388_init() 的 return 之后（永不执行），
     * 本驱动显式合并进来——否则初始化完 DAC 输出仍是关的，表现为完全没声音。 */
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x02, 0x0A), TAG, "dac on");
    ESP_RETURN_ON_ERROR(es8388_write_reg(0x04, 0x3C), TAG, "out on");
    ESP_RETURN_ON_ERROR(es8388_set_volume(20), TAG, "volume");

    ESP_LOGI(TAG, "ES8388 初始化完成（输出已使能）");
    return ESP_OK;
}
