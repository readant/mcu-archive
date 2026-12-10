/**
 * @file    myi2s.h
 * @brief   I2S 输出通道 —— 把 PCM 数据送给板载 ES8388
 *
 * 引脚取自正点原子官方 BSP（`30_music/components/BSP/MYI2S/myi2s.h`）：
 *
 *     MCLK = GPIO3    BCLK = GPIO46    WS/LRCK = GPIO9    DOUT = GPIO10
 *
 * ⚠️ **DOUT=GPIO10 是板载固定接线**（原理图上连到 ES8388 的 SDIN），
 * 杜邦线改不了。而本项目 TFT 的 CS 原本也在 GPIO10 —— 这正是 M3 必须先解决的冲突。
 * 解决方式是把 **TFT 的 CS 换到 GPIO21**（详见接线表）。
 *
 * 只实现 TX（本项目不需要录音），因此不分配 RX 通道。
 */

#pragma once

#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define MYI2S_BCLK_PIN      GPIO_NUM_46
#define MYI2S_WS_PIN        GPIO_NUM_9
#define MYI2S_DOUT_PIN      GPIO_NUM_10
#define MYI2S_MCLK_PIN      GPIO_NUM_3

/** 初始化 I2S TX（主模式、16 bit、立体声、Philips 标准）。幂等。 */
esp_err_t myi2s_init(uint32_t sample_rate);

/** 重新配置采样率（需先停止写入；内部会 reconfig 时钟）。 */
esp_err_t myi2s_set_sample_rate(uint32_t sample_rate);

/**
 * @brief 写入**单声道** PCM（s16le）。
 *
 * 之所以在外面暴露单声道接口：I2S 通道配的是立体声（ES8388 的 DAC 是双声道），
 * 而我们的音频包是单声道。转换（L=R）在这里一次性完成，
 * 上层不需要知道 I2S 的声道布局。
 *
 * @param pcm        单声道样本指针
 * @param n_samples  样本数（不是字节数）
 * @param timeout_ms 写超时
 */
esp_err_t myi2s_write_mono(const int16_t *pcm, size_t n_samples, uint32_t timeout_ms);

/** 释放 I2S 通道。 */
void myi2s_deinit(void);

#ifdef __cplusplus
}
#endif
