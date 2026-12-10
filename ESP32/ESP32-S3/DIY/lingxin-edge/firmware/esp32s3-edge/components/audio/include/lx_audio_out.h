/**
 * @file    lx_audio_out.h
 * @brief   音频输出 —— 音频包存放、解析与播报调度（M3 核心）
 *
 * 数据流：
 *
 *     PC 生成 pack.bin ──HTTP POST /audio──▶ flash `audio` 分区
 *                                              │ 启动时/上传后载入 PSRAM
 *                                              ▼
 *     cmd.audio(word_id) ──队列──▶ 播放任务 ──▶ 取 PCM ──▶ I2S ──▶ ES8388 ──▶ 喇叭
 *
 * 两个设计要点：
 *
 * 1. **整包载入 PSRAM**。包只有几百 KB（16 词 ≈ 100 KB，50 词 ≈ 330 KB），
 *    而板子有 8 MB PSRAM。一次载入后播放**没有任何 Flash I/O 延迟**，
 *    逻辑也简单得多——不需要在播放路径上做分块读取与缓冲管理。
 *
 * 2. **播放在独立任务里做**。`i2s_channel_write()` 是阻塞的（等 DMA 腾出空间），
 *    而 MQTT 消息回调跑在 MQTT 任务上下文——在那里直接播放会**阻塞整个 MQTT 连接**
 *    （心跳发不出去、遗嘱可能被误触发）。因此回调只投递 `word_id` 到队列。
 *
 * ⚠️ 硬件前置：TFT 的 CS 必须从 GPIO10 换到 GPIO21，
 *    否则本模块的 I2S DOUT（GPIO10，板载固定接线）与屏片选冲突。
 */

#pragma once

#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/** 与 PC 侧 `build_audio_pack.py --rate` 的默认值保持一致。 */
#define LX_AUDIO_DEFAULT_RATE   16000

/** `audio` 分区名（见 partitions.csv）。 */
#define LX_AUDIO_PARTITION      "audio"

/**
 * @brief 初始化音频输出：ES8388 + I2S + 播放任务，并尝试载入已有音频包。
 *
 * 幂等。即使分区里还没有包，也会成功返回——后续可用 `lx_audio_out_write_pack()`
 * 上传后再 `lx_audio_out_reload()`。
 */
esp_err_t lx_audio_out_init(void);

/** 音频包是否已就位（载入并校验通过）。 */
bool lx_audio_out_ready(void);

/** 包内词条数；未就绪时为 0。 */
uint16_t lx_audio_out_word_count(void);

/** 包内音频采样率；未就绪时为 0。 */
uint32_t lx_audio_out_sample_rate(void);

/** 请求播报一个词条（非阻塞）。返回 ESP_OK 表示已入队。 */
esp_err_t lx_audio_out_play(uint16_t word_id);

/**
 * @brief 写入音频包到 flash 分区（HTTP 上传时分块调用）。
 *
 * @param offset 若为 0，表示新的一次上传开始：会先擦除所需范围。
 * @param total  本次上传的总长度（第一次调用时传入；用于擦除范围）。
 */
esp_err_t lx_audio_out_write_pack(const void *data, size_t len,
                                  size_t offset, size_t total);

/** 上传结束：校验包并重新载入。 */
esp_err_t lx_audio_out_finish_write(void);

/** 从分区重新载入音频包（释放旧缓冲）。 */
esp_err_t lx_audio_out_reload(void);

/** 设置音量（0~33）。 */
esp_err_t lx_audio_out_set_volume(uint8_t vol);

#ifdef __cplusplus
}
#endif
