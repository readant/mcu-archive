/**
 * @file    lx_lcd.h
 * @brief   显示层：把 PC 端渲染好的 240x320 JPEG 卡片刷到 ST7789 屏上
 *
 * 设计判据（见 Lingxin/iot/docs/05-deepening-design.md §四）：
 *   终端只做「我有的硬件能直接做的事」——所以中文文案不在这里渲染，
 *   卡片在 PC 端用 PIL 画好，本层只负责「解码 + 刷屏」。
 */

#pragma once

#include <stdint.h>
#include <stddef.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/* 卡片尺寸，必须与 PC 端 card_renderer.py 保持一致 */
#define LX_LCD_WIDTH    240
#define LX_LCD_HEIGHT   320

/** 初始化 SPI 总线与 LCD 面板（含 my_spi_init） */
esp_err_t lx_lcd_init(void);

uint16_t lx_lcd_width(void);
uint16_t lx_lcd_height(void);

/**
 * @brief  用一段 JPEG 字节流刷新整屏
 *
 * 解码得到的 RGB888 会被逐条带（16 行）转成 RGB565 并刷屏，
 * 因此不需要 240x320x2 ≈ 150 KB 的整帧缓冲，内部 RAM 占用仅约 7.7 KB。
 */
esp_err_t lx_lcd_show_jpeg(const uint8_t *jpg, size_t len);

/** 用纯色填充一个矩形区域 */
esp_err_t lx_lcd_fill(uint16_t x, uint16_t y, uint16_t w, uint16_t h, uint16_t color);

/** 用板上自带字库显示 ASCII 字符串（中文请走卡片渲染） */
void lx_lcd_text(uint16_t x, uint16_t y, const char *text, uint16_t color);

/** 常用颜色 */
#define LX_BLACK    0x0000
#define LX_WHITE    0xFFFF
#define LX_RED      0xF800
#define LX_GREEN    0x07E0
#define LX_BLUE     0x001F
#define LX_YELLOW   0xFFE0
#define LX_GRAY     0x8410
#define LX_CYAN     0x07FF

#ifdef __cplusplus
}
#endif
