/**
 * @file    lx_audio_out.c
 * @brief   音频输出实现（见 lx_audio_out.h）
 *
 * Flash 分区布局（本模块自定的"外壳"，PC 侧不需要知道）：
 *
 * ```
 * offset 0      : "LXPK" (4B) + payload_len (u32)      ← 前缀，用于判断分区里有没有包
 * offset 8      : 音频包本体（格式见 lx_audio_pack.h）
 * ```
 *
 * 为什么要前缀：分区在擦除后是全 0xFF，无法凭"有没有数据"判断包是否有效；
 * 而且没有长度就无法知道该读多少到 PSRAM。8 字节前缀把这两件事一起解决了。
 */

#include "lx_audio_out.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_partition.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"

#include "es8388.h"
#include "lx_audio_pack.h"
#include "myi2s.h"

static const char *TAG = "audio";

#define PFX_MAGIC       "LXPK"
#define PFX_SIZE        8
#define FLASH_SECTOR    4096
#define PLAY_QUEUE_LEN  4

/* ------------------------------------------------------------------ 状态 */

static uint8_t          *s_pack = NULL;     /* PSRAM 中的整包 */
static size_t            s_pack_len = 0;
static uint16_t          s_count = 0;
static uint32_t          s_rate = 0;

static QueueHandle_t     s_q = NULL;
static TaskHandle_t      s_task = NULL;
static bool              s_hw_ok = false;

/* ------------------------------------------------------------------ 工具 */

static inline void wr_u32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)(v);
    p[1] = (uint8_t)(v >> 8);
    p[2] = (uint8_t)(v >> 16);
    p[3] = (uint8_t)(v >> 24);
}

static inline uint32_t rd_u32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8)
         | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static const esp_partition_t *part(void)
{
    return esp_partition_find_first(ESP_PARTITION_TYPE_DATA,
                                    (esp_partition_subtype_t)0x40,
                                    LX_AUDIO_PARTITION);
}

/* ------------------------------------------------------------------ 载入 */

esp_err_t lx_audio_out_reload(void)
{
    const esp_partition_t *p = part();
    if (p == NULL) {
        ESP_LOGE(TAG, "找不到分区 '%s'（检查 partitions.csv）", LX_AUDIO_PARTITION);
        return ESP_ERR_NOT_FOUND;
    }

    uint8_t pfx[PFX_SIZE];
    esp_err_t err = esp_partition_read(p, 0, pfx, sizeof(pfx));
    if (err != ESP_OK) {
        return err;
    }
    if (memcmp(pfx, PFX_MAGIC, 4) != 0) {
        ESP_LOGW(TAG, "分区内尚无有效音频包（前缀 magic 不符）");
        return ESP_ERR_NOT_FOUND;
    }

    uint32_t plen = rd_u32(pfx + 4);
    if (plen < LX_AUDIO_PACK_HEADER_SIZE || plen > p->size - PFX_SIZE) {
        ESP_LOGE(TAG, "包长度非法: %u", (unsigned)plen);
        return ESP_ERR_INVALID_SIZE;
    }

    /* 整包放 PSRAM：包仅数百 KB，而 PSRAM 有 8 MB。
     * 一次载入换来播放路径上的零 Flash 延迟，很划算。 */
    uint8_t *buf = heap_caps_malloc(plen, MALLOC_CAP_SPIRAM);
    if (buf == NULL) {
        ESP_LOGE(TAG, "PSRAM 分配 %u 字节失败", (unsigned)plen);
        return ESP_ERR_NO_MEM;
    }

    err = esp_partition_read(p, PFX_SIZE, buf, plen);
    if (err != ESP_OK) {
        heap_caps_free(buf);
        return err;
    }

    lx_audio_pack_info_t info;
    err = lx_audio_pack_parse_header(buf, plen, &info);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "音频包校验失败: %s", esp_err_to_name(err));
        heap_caps_free(buf);
        return err;
    }

    if (s_pack != NULL) {
        heap_caps_free(s_pack);
    }
    s_pack = buf;
    s_pack_len = plen;
    s_count = info.count;
    s_rate = info.sample_rate;

    ESP_LOGI(TAG, "音频包已载入: %u 字节 / %u 词 / %u Hz", (unsigned)plen,
             (unsigned)s_count, (unsigned)s_rate);
    return ESP_OK;
}

/* ------------------------------------------------------------------ 写入 */

esp_err_t lx_audio_out_write_pack(const void *data, size_t len,
                                  size_t offset, size_t total)
{
    const esp_partition_t *p = part();
    if (p == NULL) {
        return ESP_ERR_NOT_FOUND;
    }
    if (data == NULL || len == 0) {
        return ESP_ERR_INVALID_ARG;
    }

    if (offset == 0) {
        if (total < LX_AUDIO_PACK_HEADER_SIZE || total > p->size - PFX_SIZE) {
            ESP_LOGE(TAG, "上传长度非法: %u（分区 %u）", (unsigned)total,
                     (unsigned)p->size);
            return ESP_ERR_INVALID_SIZE;
        }
        /* 擦除范围按扇区向上取整 —— esp_partition_erase_range 要求对齐 */
        size_t need = PFX_SIZE + total;
        size_t erase_len = (need + FLASH_SECTOR - 1) & ~(size_t)(FLASH_SECTOR - 1);
        if (erase_len > p->size) {
            erase_len = p->size;
        }
        ESP_LOGI(TAG, "擦除 %u 字节准备接收音频包（%u 字节）",
                 (unsigned)erase_len, (unsigned)total);
        esp_err_t err = esp_partition_erase_range(p, 0, erase_len);
        if (err != ESP_OK) {
            ESP_LOGE(TAG, "擦除失败: %s", esp_err_to_name(err));
            return err;
        }

        uint8_t pfx[PFX_SIZE];
        memcpy(pfx, PFX_MAGIC, 4);
        wr_u32(pfx + 4, (uint32_t)total);
        err = esp_partition_write(p, 0, pfx, PFX_SIZE);
        if (err != ESP_OK) {
            ESP_LOGE(TAG, "写前缀失败: %s", esp_err_to_name(err));
            return err;
        }
    }

    /* esp_partition_write 要求 4 字节对齐；上层按 4096 分块、包本体 4 字节对齐，
     * 因此这里能保持对齐。若将来改为任意分块，此处需要加凑齐缓冲。 */
    if ((offset & 3) != 0 || (len & 3) != 0) {
        ESP_LOGE(TAG, "写入未 4 字节对齐: off=%u len=%u",
                 (unsigned)offset, (unsigned)len);
        return ESP_ERR_INVALID_ARG;
    }
    return esp_partition_write(p, PFX_SIZE + offset, data, len);
}

esp_err_t lx_audio_out_finish_write(void)
{
    return lx_audio_out_reload();
}

/* ------------------------------------------------------------------ 播放 */

static void play_task(void *arg)
{
    (void)arg;
    uint16_t wid;
    while (xQueueReceive(s_q, &wid, portMAX_DELAY) == pdTRUE) {
        if (s_pack == NULL) {
            ESP_LOGW(TAG, "音频包未就绪，无法播报 word_id=%u", (unsigned)wid);
            continue;
        }
        const uint8_t *pcm = NULL;
        size_t pcm_len = 0;
        esp_err_t err = lx_audio_pack_locate(s_pack, s_pack_len, wid, &pcm, &pcm_len);
        if (err != ESP_OK) {
            ESP_LOGW(TAG, "音频包内没有 word_id=%u（%s）", (unsigned)wid,
                     esp_err_to_name(err));
            continue;
        }

        /* 包的采样率可能与 I2S 当前配置不同——切换后再写 */
        myi2s_set_sample_rate(s_rate);

        int64_t t0 = esp_timer_get_time();
        err = myi2s_write_mono((const int16_t *)pcm, pcm_len / 2, 3000);
        int64_t ms = (esp_timer_get_time() - t0) / 1000;
        if (err == ESP_OK) {
            ESP_LOGI(TAG, "播报 word_id=%u  %u 字节  %lld ms",
                     (unsigned)wid, (unsigned)pcm_len, (long long)ms);
        } else {
            ESP_LOGE(TAG, "播报 word_id=%u 失败: %s", (unsigned)wid,
                     esp_err_to_name(err));
        }
    }
}

/* ------------------------------------------------------------------ 对外 */

esp_err_t lx_audio_out_init(void)
{
    /* ES8388 与 I2S 各自幂等。硬件失败不阻断——可能只是还没换 CS 引脚，
     * 或喇叭没接；此时仍应能通过 HTTP/MQTT 观测设备状态。 */
    esp_err_t e1 = es8388_init();
    if (e1 != ESP_OK) {
        ESP_LOGE(TAG, "ES8388 初始化失败: %s（检查 I2C 是否接好）", esp_err_to_name(e1));
    }
    esp_err_t e2 = myi2s_init(LX_AUDIO_DEFAULT_RATE);
    if (e2 != ESP_OK) {
        ESP_LOGE(TAG, "I2S 初始化失败: %s", esp_err_to_name(e2));
    }
    s_hw_ok = (e1 == ESP_OK && e2 == ESP_OK);

    if (s_q == NULL) {
        s_q = xQueueCreate(PLAY_QUEUE_LEN, sizeof(uint16_t));
        if (s_q == NULL) {
            return ESP_ERR_NO_MEM;
        }
    }
    if (s_task == NULL) {
        /* 栈 4 KB：播放路径本身不深，但日志格式化需要余量 */
        if (xTaskCreate(play_task, "lx_audio", 4096, NULL, 5, &s_task) != pdPASS) {
            return ESP_ERR_NO_MEM;
        }
    }

    esp_err_t err = lx_audio_out_reload();
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "暂无音频包，等待 POST /audio 上传");
    }
    return s_hw_ok ? ESP_OK : ESP_FAIL;
}

bool lx_audio_out_ready(void)      { return s_pack != NULL; }
uint16_t lx_audio_out_word_count(void) { return s_count; }
uint32_t lx_audio_out_sample_rate(void) { return s_rate; }

esp_err_t lx_audio_out_play(uint16_t word_id)
{
    if (s_q == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    /* 队列满说明积压——丢弃最旧的请求比阻塞调用方（MQTT 回调）好。
     * 词表是"播报最新一句"，积压的旧词没有播报价值。 */
    if (xQueueSend(s_q, &word_id, 0) != pdTRUE) {
        uint16_t drop;
        xQueueReceive(s_q, &drop, 0);
        if (xQueueSend(s_q, &word_id, 0) != pdTRUE) {
            return ESP_ERR_TIMEOUT;
        }
        ESP_LOGW(TAG, "播放队列满，丢弃 word_id=%u", (unsigned)drop);
    }
    return ESP_OK;
}

esp_err_t lx_audio_out_set_volume(uint8_t vol)
{
    return es8388_set_volume(vol);
}
