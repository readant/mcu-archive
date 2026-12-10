/**
 * @file    lx_audio_pack.c
 * @brief   音频包解析实现（见 lx_audio_pack.h）
 *
 * 全部字节读取都显式按小端组装。这样做而不是 `memcpy` 结构体，有两个原因：
 *   1. 结构体会有对齐填充，布局不可移植；PC 侧的 struct 布局也未必一致。
 *   2. ESP32-S3 虽然支持非对齐访问，但显式组装让"契约"在代码里可见。
 */

#include "lx_audio_pack.h"

#include <string.h>

static inline uint16_t rd_u16(const uint8_t *p)
{
    return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}

static inline uint32_t rd_u32(const uint8_t *p)
{
    return (uint32_t)p[0]
         | ((uint32_t)p[1] << 8)
         | ((uint32_t)p[2] << 16)
         | ((uint32_t)p[3] << 24);
}

esp_err_t lx_audio_pack_parse_header(const uint8_t *buf, size_t len,
                                     lx_audio_pack_info_t *info)
{
    if (buf == NULL || info == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    if (len < LX_AUDIO_PACK_HEADER_SIZE) {
        return ESP_ERR_INVALID_SIZE;
    }
    if (memcmp(buf, "LXAP", 4) != 0) {
        return ESP_ERR_INVALID_RESPONSE;        /* magic 不符：不是本项目的包 */
    }

    uint16_t version = rd_u16(buf + 4);
    if (version != LX_AUDIO_PACK_VERSION) {
        return ESP_ERR_NOT_SUPPORTED;
    }

    uint16_t count = rd_u16(buf + 6);
    uint32_t rate  = rd_u32(buf + 8);
    uint32_t data_off = rd_u32(buf + 12);

    uint32_t expect = LX_AUDIO_PACK_HEADER_SIZE
                    + (uint32_t)LX_AUDIO_PACK_INDEX_SIZE * count;
    if (data_off != expect) {
        return ESP_ERR_INVALID_RESPONSE;        /* 头与索引表不自洽 */
    }
    if (len < data_off) {
        return ESP_ERR_INVALID_SIZE;
    }
    if (rate == 0) {
        return ESP_ERR_INVALID_RESPONSE;
    }

    info->count = count;
    info->sample_rate = rate;
    info->data_offset = data_off;
    return ESP_OK;
}

esp_err_t lx_audio_pack_get_entry(const uint8_t *buf, size_t len,
                                  uint16_t index, lx_audio_entry_t *out)
{
    if (buf == NULL || out == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    lx_audio_pack_info_t info;
    esp_err_t err = lx_audio_pack_parse_header(buf, len, &info);
    if (err != ESP_OK) {
        return err;
    }
    if (index >= info.count) {
        return ESP_ERR_NOT_FOUND;
    }

    const uint8_t *p = buf + LX_AUDIO_PACK_HEADER_SIZE
                     + (size_t)LX_AUDIO_PACK_INDEX_SIZE * index;
    out->word_id = rd_u16(p);
    out->offset  = rd_u32(p + 4);
    out->length  = rd_u32(p + 8);

    /* 越界校验：坏索引项不能让它后面的读越出缓冲区 */
    if (info.data_offset + out->offset + out->length > len) {
        return ESP_ERR_INVALID_SIZE;
    }
    return ESP_OK;
}

esp_err_t lx_audio_pack_find(const uint8_t *buf, size_t len,
                             uint16_t word_id, lx_audio_entry_t *out)
{
    lx_audio_pack_info_t info;
    esp_err_t err = lx_audio_pack_parse_header(buf, len, &info);
    if (err != ESP_OK) {
        return err;
    }

    for (uint16_t i = 0; i < info.count; i++) {
        lx_audio_entry_t e;
        err = lx_audio_pack_get_entry(buf, len, i, &e);
        if (err != ESP_OK) {
            return err;
        }
        if (e.word_id == word_id) {
            *out = e;
            return ESP_OK;
        }
    }
    return ESP_ERR_NOT_FOUND;
}

esp_err_t lx_audio_pack_locate(const uint8_t *buf, size_t len,
                               uint16_t word_id,
                               const uint8_t **pcm, size_t *pcm_len)
{
    if (pcm == NULL || pcm_len == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    lx_audio_pack_info_t info;
    esp_err_t err = lx_audio_pack_parse_header(buf, len, &info);
    if (err != ESP_OK) {
        return err;
    }

    lx_audio_entry_t e;
    err = lx_audio_pack_find(buf, len, word_id, &e);
    if (err != ESP_OK) {
        return err;
    }

    *pcm = buf + info.data_offset + e.offset;
    *pcm_len = e.length;
    return ESP_OK;
}
