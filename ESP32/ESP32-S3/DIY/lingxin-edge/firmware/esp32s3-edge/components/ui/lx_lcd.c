/**
 * @file    lx_lcd.c
 * @brief   显示层实现：JPEG → RGB565 流式刷屏
 *
 * 关键取舍：不做整帧缓冲。
 *   ROM 的 tjpgd（ESP32-S3）按 16x16 的 MCU 矩形回调，正好是一条条带。
 *   于是每次只需一小块 DMA 内存（240 x 16 x 2 ≈ 7.7 KB），
 *   解完一条带就刷一条带 —— 省下约 150 KB 帧缓冲，也不必依赖 PSRAM 做 DMA。
 *
 * 字节序：官方例程 01-基础例程-camera 直接把原生小端 RGB565 帧缓冲交给
 *   esp_lcd_panel_draw_bitmap（面板配置里的 data_endian 已处理），
 *   因此这里写入时**不做手工字节交换**——那正是 P0 阶段"整屏偏紫"的坑。
 */

#include <string.h>
#include "esp_log.h"
#include "esp_heap_caps.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"

#include "lx_lcd.h"
#include "spilcd.h"
#include "my_spi.h"
#include "esp_jpg_decode.h"

static const char *TAG = "lx_lcd";

/* spilcd.c 中的全局句柄 */
extern esp_lcd_panel_handle_t panel_handle;

/* 每条带的行数。tjpgd 的 MCU 高度为 16，取 16 可保证一次解码回调恰好填满一条带 */
#define STRIPE_ROWS     16

typedef struct {
    const uint8_t *jpg;
    size_t         len;
    uint16_t      *stripe;      /* 一条带的 RGB565 缓冲（DMA 可达） */
    uint16_t       stripe_y;    /* 当前条带起始行；0xFFFF 表示空 */
    uint16_t       img_w;
    uint16_t       img_h;
    bool           started;
    bool           failed;
} jpg_ctx_t;

/* ------------------------------------------------------------------ */
/* 基础                                                               */
/* ------------------------------------------------------------------ */

esp_err_t lx_lcd_init(void)
{
    ESP_ERROR_CHECK(my_spi_init());
    ESP_ERROR_CHECK(spilcd_init());
    /* spilcd_init 内部默认横屏；本项目卡片是 240x320 竖屏 */
    spilcd_display_dir(0);
    ESP_LOGI(TAG, "面板就绪 %ux%u", lx_lcd_width(), lx_lcd_height());
    return ESP_OK;
}

uint16_t lx_lcd_width(void)  { return spilcddev.width; }
uint16_t lx_lcd_height(void) { return spilcddev.height; }

esp_err_t lx_lcd_fill(uint16_t x, uint16_t y, uint16_t w, uint16_t h, uint16_t color)
{
    uint16_t *line = heap_caps_malloc((size_t)w * sizeof(uint16_t), MALLOC_CAP_DMA);
    if (line == NULL) {
        return ESP_ERR_NO_MEM;
    }
    for (uint16_t i = 0; i < w; i++) {
        line[i] = color;
    }
    esp_err_t err = ESP_OK;
    for (uint16_t row = 0; row < h; row++) {
        err = spilcd_show_pic(x, y + row, w, 1, line);
        if (err != ESP_OK) {
            break;
        }
    }
    heap_caps_free(line);
    return err;
}

void lx_lcd_text(uint16_t x, uint16_t y, const char *text, uint16_t color)
{
    /* spilcd_show_string 的签名需要非 const 指针，这里做一次转换 */
    spilcd_show_string(x, y, lx_lcd_width() - x, 16, 16, (char *)text, color);
}

/* ------------------------------------------------------------------ */
/* JPEG 流式解码                                                      */
/* ------------------------------------------------------------------ */

static size_t jpg_reader(void *arg, size_t index, uint8_t *buf, size_t len)
{
    jpg_ctx_t *c = (jpg_ctx_t *)arg;
    if (index >= c->len) {
        return 0;
    }
    size_t n = c->len - index;
    if (n > len) {
        n = len;
    }

    /* ⚠️ 关键：tjpgd 会用 buf == NULL 回调输入函数来表示"跳过 n 字节"
     * （ESP32-S3 的 ROM 版就是这样，见 tjpgd 的 skip 路径）。
     * 此时只推进游标、不做 memcpy —— 否则就是对 NULL 解引用，
     * 现象是 StoreProhibited（实测踩过）。 */
    if (buf == NULL) {
        return n;
    }

    memcpy(buf, c->jpg + index, n);
    return n;
}

static void flush_stripe(jpg_ctx_t *c)
{
    if (c->stripe == NULL || c->stripe_y == 0xFFFF) {
        return;
    }
    uint16_t rows = STRIPE_ROWS;
    if ((uint32_t)c->stripe_y + rows > c->img_h) {
        rows = (uint16_t)(c->img_h - c->stripe_y);
    }
    if (rows > 0) {
        esp_err_t err = spilcd_show_pic(0, c->stripe_y, c->img_w, rows, c->stripe);
        if (err != ESP_OK) {
            ESP_LOGW(TAG, "条带 %u 刷屏失败: %s", c->stripe_y, esp_err_to_name(err));
            c->failed = true;
        }
    }
    c->stripe_y = 0xFFFF;
}

static bool jpg_writer(void *arg, uint16_t x, uint16_t y, uint16_t w, uint16_t h, uint8_t *data)
{
    jpg_ctx_t *c = (jpg_ctx_t *)arg;

    /* data == NULL 是 esp_jpg_decode 的"开始/结束"通知 */
    if (data == NULL) {
        if (!c->started) {
            c->started = true;
            c->img_w = (w > LX_LCD_WIDTH)  ? LX_LCD_WIDTH  : w;
            c->img_h = (h > LX_LCD_HEIGHT) ? LX_LCD_HEIGHT : h;
            c->stripe = heap_caps_malloc((size_t)c->img_w * STRIPE_ROWS * sizeof(uint16_t),
                                         MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
            if (c->stripe == NULL) {
                ESP_LOGE(TAG, "条带缓冲分配失败（%u x %d）", c->img_w, STRIPE_ROWS);
                c->failed = true;
                return false;
            }
            ESP_LOGD(TAG, "图像 %ux%u", c->img_w, c->img_h);
        } else {
            flush_stripe(c);
        }
        return !c->failed;
    }

    if (!c->started || c->failed) {
        return false;
    }

    /* 换条带：tjpgd 按 y 递增输出，y 变化即上一带已满 */
    if (c->stripe_y == 0xFFFF) {
        c->stripe_y = y;
    } else if (y != c->stripe_y) {
        flush_stripe(c);
        c->stripe_y = y;
    }

    if (x >= c->img_w || y >= c->img_h) {
        return true;
    }

    /* 裁掉超出屏幕的部分 */
    uint16_t cw = ((uint32_t)x + w > c->img_w) ? (uint16_t)(c->img_w - x) : w;
    uint16_t ch = h;
    if ((uint32_t)y + ch > c->img_h) {
        ch = (uint16_t)(c->img_h - y);
    }
    if ((uint32_t)y + ch > (uint32_t)c->stripe_y + STRIPE_ROWS) {
        ch = (uint16_t)((uint32_t)c->stripe_y + STRIPE_ROWS - y);
    }

    for (uint16_t row = 0; row < ch; row++) {
        /* ROM 版 tjpgd 的 JD_FORMAT 为 0 —— 输出 RGB888，每像素 3 字节 */
        const uint8_t *src = data + (size_t)row * w * 3;
        uint16_t *dst = c->stripe + (size_t)(y - c->stripe_y + row) * c->img_w + x;
        for (uint16_t i = 0; i < cw; i++) {
            uint8_t r = src[i * 3 + 0];
            uint8_t g = src[i * 3 + 1];
            uint8_t b = src[i * 3 + 2];
            dst[i] = (uint16_t)(((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3));
        }
    }
    return true;
}

esp_err_t lx_lcd_show_jpeg(const uint8_t *jpg, size_t len)
{
    if (jpg == NULL || len < 4) {
        return ESP_ERR_INVALID_ARG;
    }

    jpg_ctx_t ctx = {
        .jpg      = jpg,
        .len      = len,
        .stripe   = NULL,
        .stripe_y = 0xFFFF,
        .started  = false,
        .failed   = false,
    };

    esp_err_t err = esp_jpg_decode(len, JPG_SCALE_NONE, jpg_reader, jpg_writer, &ctx);

    if (ctx.stripe != NULL) {
        heap_caps_free(ctx.stripe);
    }
    if (ctx.failed) {
        return ESP_ERR_NO_MEM;
    }
    return err;
}
