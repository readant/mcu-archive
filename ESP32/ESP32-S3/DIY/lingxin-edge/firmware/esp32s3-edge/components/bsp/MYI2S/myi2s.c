/**
 * @file    myi2s.c
 * @brief   I2S TX 实现（IDF v5.x 新 I2S 驱动）
 *
 * 配置取自正点原子官方 `myi2s.c`（主模式 / 16 bit / 立体声 / Philips / MCLK×256），
 * 仅把采样率改为**参数化**——官方写死 44100，本项目用 16000（语音足够）。
 */

#include "myi2s.h"

#include <string.h>

#include "driver/i2s_std.h"
#include "esp_check.h"
#include "esp_log.h"

static const char *TAG = "myi2s";

#define MYI2S_PORT          I2S_NUM_0
#define MYI2S_MCLK_MULT     256

/** 单声道→立体声转换的分块大小（样本数）。512 样本 = 1 KB 输入 / 2 KB 输出。 */
#define MONO_CHUNK          512

static i2s_chan_handle_t s_tx = NULL;
static uint32_t          s_rate = 0;

/* 转换缓冲：静态分配，避免播放路径上出现堆分配（碎片与失败点都更少）。
 * 注意：这不是可重入的——播放由单一任务串行驱动，故安全。 */
static int16_t s_stereo[MONO_CHUNK * 2];

/* ---------------------------------------------------------------------- */

esp_err_t myi2s_init(uint32_t sample_rate)
{
    if (s_tx != NULL) {
        return ESP_OK;                          /* 幂等 */
    }
    if (sample_rate == 0) {
        return ESP_ERR_INVALID_ARG;
    }

    i2s_chan_config_t chan_cfg = I2S_CHANNEL_DEFAULT_CONFIG(MYI2S_PORT, I2S_ROLE_MASTER);
    chan_cfg.auto_clear = true;                 /* 自动清 DMA 残留，避免杂音 */
    /* 只要 TX，不分配 RX */
    ESP_RETURN_ON_ERROR(i2s_new_channel(&chan_cfg, &s_tx, NULL), TAG, "new channel");

    i2s_std_config_t std_cfg = {
        .clk_cfg = {
            .sample_rate_hz = sample_rate,
            .clk_src        = I2S_CLK_SRC_DEFAULT,
            .mclk_multiple  = MYI2S_MCLK_MULT,
        },
        .slot_cfg = {
            .data_bit_width = I2S_DATA_BIT_WIDTH_16BIT,
            .slot_bit_width = I2S_SLOT_BIT_WIDTH_AUTO,
            .slot_mode      = I2S_SLOT_MODE_STEREO,
            .slot_mask      = I2S_STD_SLOT_BOTH,
            .ws_width       = I2S_DATA_BIT_WIDTH_16BIT,
            .ws_pol         = false,
            .bit_shift      = true,
            .left_align     = true,
            .big_endian     = false,
            .bit_order_lsb  = false,
        },
        .gpio_cfg = {
            .mclk = MYI2S_MCLK_PIN,
            .bclk = MYI2S_BCLK_PIN,
            .ws   = MYI2S_WS_PIN,
            .dout = MYI2S_DOUT_PIN,
            .din  = I2S_GPIO_UNUSED,            /* 不录音 */
            .invert_flags = { false, false, false },
        },
    };

    ESP_RETURN_ON_ERROR(i2s_channel_init_std_mode(s_tx, &std_cfg), TAG, "init std");
    ESP_RETURN_ON_ERROR(i2s_channel_enable(s_tx), TAG, "enable");

    s_rate = sample_rate;
    ESP_LOGI(TAG, "I2S TX 就绪: %u Hz, MCLK=%d BCLK=%d WS=%d DOUT=%d",
             (unsigned)sample_rate, (int)MYI2S_MCLK_PIN, (int)MYI2S_BCLK_PIN,
             (int)MYI2S_WS_PIN, (int)MYI2S_DOUT_PIN);
    return ESP_OK;
}

esp_err_t myi2s_set_sample_rate(uint32_t sample_rate)
{
    if (s_tx == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    if (sample_rate == s_rate) {
        return ESP_OK;
    }
    /* 改时钟前必须先停通道，否则返回 ESP_ERR_INVALID_STATE */
    ESP_RETURN_ON_ERROR(i2s_channel_disable(s_tx), TAG, "disable");
    i2s_std_clk_config_t clk = {
        .sample_rate_hz = sample_rate,
        .clk_src        = I2S_CLK_SRC_DEFAULT,
        .mclk_multiple  = MYI2S_MCLK_MULT,
    };
    esp_err_t err = i2s_channel_reconfig_std_clock(s_tx, &clk);
    esp_err_t err2 = i2s_channel_enable(s_tx);
    if (err != ESP_OK || err2 != ESP_OK) {
        ESP_LOGE(TAG, "改采样率失败: %s / %s", esp_err_to_name(err), esp_err_to_name(err2));
        return err != ESP_OK ? err : err2;
    }
    s_rate = sample_rate;
    ESP_LOGI(TAG, "采样率改为 %u Hz", (unsigned)sample_rate);
    return ESP_OK;
}

esp_err_t myi2s_write_mono(const int16_t *pcm, size_t n_samples, uint32_t timeout_ms)
{
    if (s_tx == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    if (pcm == NULL || n_samples == 0) {
        return ESP_OK;
    }

    size_t done = 0;
    while (done < n_samples) {
        size_t chunk = n_samples - done;
        if (chunk > MONO_CHUNK) {
            chunk = MONO_CHUNK;
        }
        /* 单声道 → 左右声道相同，这样接任一声道都能听到。
         * 用 memcpy 逐样本读取（而不是直接解引用 int16_t*）：
         * 音频包里的 PCM 由「头部 + 索引表 + 数据区」拼接而成，
         * 其起始地址**不保证 2 字节对齐**，直接按 int16_t* 解引用是未定义行为。 */
        for (size_t i = 0; i < chunk; i++) {
            int16_t v;
            memcpy(&v, (const uint8_t *)pcm + (done + i) * sizeof(int16_t),
                   sizeof(v));
            s_stereo[i * 2]     = v;
            s_stereo[i * 2 + 1] = v;
        }
        size_t bytes = chunk * 2 * sizeof(int16_t);
        size_t written = 0;
        esp_err_t err = i2s_channel_write(s_tx, s_stereo, bytes, &written, timeout_ms);
        if (err != ESP_OK) {
            ESP_LOGE(TAG, "写 I2S 失败: %s", esp_err_to_name(err));
            return err;
        }
        done += chunk;
    }
    return ESP_OK;
}

void myi2s_deinit(void)
{
    if (s_tx != NULL) {
        i2s_channel_disable(s_tx);
        i2s_del_channel(s_tx);
        s_tx = NULL;
        s_rate = 0;
    }
}
