---
title: 第33章 RGB显示屏实验
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - RGB显示屏
  - LCD
  - LCD_CAM
aliases:
  - RGB显示屏
  - LCD显示
  - RGB接口LCD
---

# 第33章 RGB显示屏实验

## 概述

本章介绍如何使用ESP32-S3的==LCD_CAM控制器==驱动==RGB接口LCD==。RGB接口是一种==并行接口==，相比SPI接口具有更高的数据传输速率，能够实现更高的刷新率和更好的显示效果。

## 核心知识点

### 1. RGB接口LCD特点

| 特性 | 说明 |
|------|------|
| 接口类型 | ==RGB并行接口==（DE模式/HSYNC-VSYNC模式） |
| 数据位宽 | 通常16位（RGB565） |
| 传输速率 | ==远高于SPI==，适合高分辨率高刷新率 |
| 控制器 | ESP32-S3内置==LCD_CAM控制器== |
| 典型分辨率 | 240x240, 320x240, 480x480, 800x480 |
| 典型刷新率 | 30~60 FPS |

> [!important] RGB接口 vs SPI接口
> - ==RGB接口==：并行传输，速度快，适合高分辨率高刷新率显示
> - ==SPI接口==：串行传输，引脚少，但速度受限
> RGB接口的==数据位宽==决定了每像素传输所需的时钟周期数，16位RGB565每像素只需1个时钟周期。

### 2. LCD_CAM控制器

ESP32-S3的LCD_CAM控制器是一个多功能外设，支持：

- ==RGB LCD==（并行接口）
- I8080 LCD（Intel 8080接口）
- 摄像头DVP接口
- MIPI接口（部分型号）

### 3. 颜色格式

#### RGB565格式

RGB565是最常用的16位颜色格式，每个像素占==2字节==：

```
| R(5位) | G(6位) | B(5位) |
  15~11     10~5     4~0
```

```c
// RGB565颜色转换宏
#define COLOR_RGB565(r, g, b)  (((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3))

// 常用颜色定义
#define COLOR_BLACK   0x0000
#define COLOR_WHITE   0xFFFF
#define COLOR_RED     0xF800
#define COLOR_GREEN   0x07E0
#define COLOR_BLUE    0x001F
#define COLOR_YELLOW  0xFFE0
#define COLOR_CYAN    0x07FF
#define COLOR_MAGENTA 0xF81F
```

> [!tip] 颜色精度
> RGB565中绿色通道分配了6位（比红蓝多1位），这是因为==人眼对绿色更敏感==，这样可以获得更好的色彩还原效果。

### 4. 刷新率计算

```
刷新率 = PCLK频率 / (水平总像素 × 垂直总行数)
```

例如：PCLK=16MHz，分辨率480x480（含消隐区）：
```
刷新率 = 16,000,000 / (525 × 525) ≈ 58 FPS
```

## 关键API函数

### esp_lcd_new_panel_io_rgb()

创建RGB接口的LCD面板IO。

```c
esp_err_t esp_lcd_new_panel_io_rgb(esp_lcd_panel_io_handle_t lcd_io_handle,
                                     const esp_lcd_rgb_panel_config_t *panel_config,
                                     esp_lcd_panel_io_handle_t *ret_io_handle);
```

**esp_lcd_rgb_panel_config_t 结构体主要成员**：

| 成员 | 说明 |
|------|------|
| `clk_src` | 时钟源选择 |
| `data_width` | 数据位宽（通常16位） |
| `de_gpio_num` | DE（数据使能）引脚 |
| `pclk_gpio_num` | 像素时钟引脚 |
| `vsync_gpio_num` | 垂直同步引脚 |
| `hsync_gpio_num` | 水平同步引脚 |
| `disp_gpio_num` | 显示使能引脚 |
| `data_gpio_nums` | 数据引脚数组 |
| `timings` | 时序参数（分辨率、消隐区等） |
| `bounce_buffer_size_px` | 弹跳缓冲区大小（像素数） |

### esp_lcd_new_panel_st7789()

创建ST7789 LCD面板驱动。

```c
esp_err_t esp_lcd_new_panel_st7789(const esp_lcd_panel_dev_config_t *panel_dev_config,
                                     esp_lcd_panel_io_handle_t io_handle,
                                     esp_lcd_panel_handle_t *ret_panel);
```

### esp_lcd_panel_draw_bitmap()

在指定区域绘制位图。

```c
esp_err_t esp_lcd_panel_draw_bitmap(esp_lcd_panel_handle_t panel,
                                     int x_start, int y_start,
                                     int x_end, int y_end,
                                     const void *color_data);
```

### esp_lcd_panel_fill_rect()

填充矩形区域。

```c
esp_err_t esp_lcd_panel_fill_rect(esp_lcd_panel_handle_t panel,
                                   int x_start, int y_start,
                                   int x_end, int y_end,
                                     uint16_t color);
```

## 代码示例

### RGB LCD显示彩色图形

```c
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_vendor.h"
#include "esp_lcd_panel_ops.h"
#include "esp_log.h"

static const char *TAG = "RGB_LCD";

// 引脚定义（根据实际开发板修改）
#define LCD_PCLK_GPIO    47
#define LCD_VSYNC_GPIO   41
#define LCD_HSYNC_GPIO   39
#define LCD_DE_GPIO      40
#define LCD_DISP_GPIO    45

// 数据引脚（16位）
#define LCD_DATA_GPIO_START  8
#define LCD_DATA_GPIO_END    23

// 分辨率
#define LCD_H_RES  480
#define LCD_V_RES  480

static esp_lcd_panel_handle_t panel_handle = NULL;

/**
 * @brief 初始化RGB LCD
 */
void rgb_lcd_init(void)
{
    // 1. 配置RGB面板
    esp_lcd_rgb_panel_config_t panel_config = {
        .clk_src = LCD_CLK_SRC_PLL160M,
        .data_width = 16,  // RGB565

        // 控制引脚
        .de_gpio_num = LCD_DE_GPIO,
        .pclk_gpio_num = LCD_PCLK_GPIO,
        .vsync_gpio_num = LCD_VSYNC_GPIO,
        .hsync_gpio_num = LCD_HSYNC_GPIO,
        .disp_gpio_num = LCD_DISP_GPIO,

        // 数据引脚
        .data_gpio_nums = {
            8, 9, 10, 11, 12, 13, 14, 15,
            16, 17, 18, 19, 20, 21, 22, 23
        },
        .data_gpio_num_count = 16,

        // 时序参数
        .timings = {
            .pclk_hz = 16000000,         // 像素时钟16MHz
            .h_res = LCD_H_RES,          // 水平分辨率
            .v_res = LCD_V_RES,          // 垂直分辨率
            .hsync_back_porch = 10,
            .hsync_front_porch = 10,
            .hsync_pulse_width = 8,
            .vsync_back_porch = 10,
            .vsync_front_porch = 10,
            .vsync_pulse_width = 8,
            .flags.pclk_active_neg = true,
        },

        .bounce_buffer_size_px = LCD_H_RES * 10,
        .flags.fb_in_psram = true,       // 帧缓冲区使用PSRAM
    };

    // 2. 创建RGB面板IO
    ESP_ERROR_CHECK(esp_lcd_new_rgb_panel(&panel_config, &panel_handle));

    // 3. 复位LCD
    ESP_ERROR_CHECK(esp_lcd_panel_reset(panel_handle));

    // 4. 初始化LCD面板
    ESP_ERROR_CHECK(esp_lcd_panel_init(panel_handle));

    ESP_LOGI(TAG, "RGB LCD初始化完成，分辨率: %dx%d",
             LCD_H_RES, LCD_V_RES);
}

/**
 * @brief 绘制彩色条纹
 */
void draw_color_bars(void)
{
    uint16_t colors[] = {
        COLOR_RED, COLOR_GREEN, COLOR_BLUE,
        COLOR_YELLOW, COLOR_CYAN, COLOR_MAGENTA,
        COLOR_WHITE, COLOR_BLACK
    };

    int bar_width = LCD_H_RES / (sizeof(colors) / sizeof(colors[0]));

    for (int i = 0; i < sizeof(colors) / sizeof(colors[0]); i++) {
        int x_start = i * bar_width;
        int x_end = (i + 1) * bar_width;
        esp_lcd_panel_fill_rect(panel_handle, x_start, 0, x_end, LCD_V_RES,
                                colors[i]);
    }
}

/**
 * @brief 绘制渐变色
 */
void draw_gradient(void)
{
    uint16_t *buf = heap_caps_malloc(LCD_H_RES * sizeof(uint16_t),
                                      MALLOC_CAP_DMA);

    for (int y = 0; y < LCD_V_RES; y++) {
        // 从蓝色渐变到红色
        uint8_t r = (uint8_t)((float)y / LCD_V_RES * 255);
        uint8_t b = (uint8_t)((float)(LCD_V_RES - y) / LCD_V_RES * 255);
        uint16_t color = COLOR_RGB565(r, 0, b);

        for (int x = 0; x < LCD_H_RES; x++) {
            buf[x] = color;
        }
        esp_lcd_panel_draw_bitmap(panel_handle, 0, y, LCD_H_RES, y + 1, buf);
    }

    free(buf);
}

void app_main(void)
{
    rgb_lcd_init();

    // 绘制彩色条纹
    draw_color_bars();
    vTaskDelay(pdMS_TO_TICKS(3000));

    // 绘制渐变色
    draw_gradient();
}
```

## 注意事项

> [!warning] PSRAM需求
> RGB LCD需要==大量内存==作为帧缓冲区。例如480x480x2字节（RGB565）= 约460KB。==必须使用PSRAM==，否则内存不足。

> [!important] 引脚资源
> RGB接口需要==大量GPIO引脚==（16位数据 + 控制信号），使用前需确认引脚不被其他外设占用。

> [!note] 时序配置
| LCD时序参数（消隐区、脉冲宽度等）必须与==LCD数据手册==匹配，否则显示异常或无显示。

> [!tip] 弹跳缓冲区
> `bounce_buffer_size_px` 设置弹跳缓冲区大小。较大的缓冲区可以提高传输效率，但占用更多内存。建议设置为==至少一行像素==。

## 相关链接

- [[32-IIC-QMA6100P]] — 上一章内容
- [[34-RGB触摸屏]] — 下一章：RGB触摸屏

---

> 上一篇：[[32-IIC-QMA6100P]] | 下一篇：[[34-RGB触摸屏]]
