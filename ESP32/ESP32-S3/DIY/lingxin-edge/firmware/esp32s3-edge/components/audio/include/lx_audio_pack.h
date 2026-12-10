/**
 * @file    lx_audio_pack.h
 * @brief   预生成音频包的解析（设备侧）
 *
 * 与 PC 侧 `Lingxin/iot/audio/pack.py` **逐字节对应**——又是一份双侧契约。
 * 包格式（全部小端）：
 *
 * ```
 * 偏移  长度      内容
 * 0     4        magic  "LXAP"
 * 4     2        version (u16) = 1
 * 6     2        count   (u16)
 * 8     4        sample_rate (u32)
 * 12    4        data_offset (u32) = 16 + count*12
 * 16    count*12 索引表：{ word_id u16, reserved u16, offset u32, length u32 }
 * data_offset…   数据区：各词条 PCM s16le 连续存放
 * ```
 *
 * 本模块**只做解析**，不碰 flash、不碰 I2S——因此它的正确性可以脱离硬件判断。
 * 所有读取都显式按小端组装，不依赖结构体布局与非对齐访问。
 */

#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define LX_AUDIO_PACK_VERSION       1
#define LX_AUDIO_PACK_HEADER_SIZE   16
#define LX_AUDIO_PACK_INDEX_SIZE    12

/** 包内单条索引项（已展开为便于使用的字段）。 */
typedef struct {
    uint16_t word_id;
    uint32_t offset;        /**< 相对**数据区起点**的偏移 */
    uint32_t length;        /**< PCM 字节数 */
} lx_audio_entry_t;

/** 包头信息。 */
typedef struct {
    uint16_t count;         /**< 词条数 */
    uint32_t sample_rate;   /**< PCM 采样率 */
    uint32_t data_offset;   /**< 数据区起点（包内绝对偏移） */
} lx_audio_pack_info_t;

/**
 * @brief 解析包头。
 *
 * 严格校验 magic / 版本 / data_offset 自洽性——与 PC 侧 `parse()` 同一套规则。
 * 坏包必须在**进入播放路径之前**就被拒绝。
 */
esp_err_t lx_audio_pack_parse_header(const uint8_t *buf, size_t len,
                                     lx_audio_pack_info_t *info);

/** 取第 `index` 个索引项（0-based）。 */
esp_err_t lx_audio_pack_get_entry(const uint8_t *buf, size_t len,
                                  uint16_t index, lx_audio_entry_t *out);

/**
 * @brief 按 `word_id` 查找词条。
 *
 * @return ESP_OK 找到；ESP_ERR_NOT_FOUND 该 id 不在包里。
 */
esp_err_t lx_audio_pack_find(const uint8_t *buf, size_t len,
                             uint16_t word_id, lx_audio_entry_t *out);

/**
 * @brief 定位某词条 PCM 在 buf 中的绝对指针与长度。
 *
 * 调用方仍需自带 buf（通常是直接从 flash 分区映射或读入的缓冲区）。
 */
esp_err_t lx_audio_pack_locate(const uint8_t *buf, size_t len,
                               uint16_t word_id,
                               const uint8_t **pcm, size_t *pcm_len);

#ifdef __cplusplus
}
#endif
