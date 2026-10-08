---
title: 第22章 SPI驱动LCD显示屏
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - SPI
  - LCD
  - ST7789
  - ILI9341
aliases:
  - SPI驱动LCD
  - LCD显示屏
  - 第22章
---

# 第22章 SPI驱动LCD显示屏

## 概述

本章是整个教程中==非常重要==的一章，介绍如何使用 ESP32-S3 的 SPI 接口驱动 LCD 显示屏。相比 I2C 驱动的 OLED（参见 [[21-IIC-OLED]]），SPI LCD 具有更高的刷新速率、更大的显示尺寸和更丰富的色彩表现力，是嵌入式 GUI 开发的核心外设。

> [!important] 本章重要性
> SPI LCD 是后续章节中多个实验的显示基础，掌握本章内容对于后续学习 RTC、ADC 等章节的数据可视化展示至关重要。

---

## 一、SPI协议基础

### 1.1 SPI总线简介

SPI（Serial Peripheral Interface）是一种==全双工==、==同步==串行总线协议，由 Motorola 公司开发。相比 I2C，SPI 的通信速度更快，适合高速数据传输。

SPI 使用四根信号线：

| 信号线 | 全称 | 说明 |
|--------|------|------|
| SCLK | Serial Clock | 时钟线，由主机产生 |
| MOSI | Master Out Slave In | 主机输出，从机输入 |
| MISO | Master In Slave Out | 主机输入，从机输出 |
| CS（SS） | Chip Select | 片选信号，低电平有效 |

> [!tip] SPI vs I2C 对比
> | 特性 | SPI | I2C |
> |------|-----|-----|
> | 通信方式 | ==全双工== | ==半双工== |
> | 信号线数量 | 4根（+每设备1根CS） | 2根 |
> | 通信速度 | 更快（可达80MHz+） | 较慢（最高1Mbps快速模式+） |
> | 设备寻址 | 片选信号 | 地址字节 |
> | 多设备支持 | 需要多个CS引脚 | 共享总线，地址区分 |
> | 从机数量 | 受CS引脚限制 | 理论上127个 |

### 1.2 SPI模式（CPOL/CPHA）

SPI 通过 ==CPOL==（Clock Polarity，时钟极性）和 ==CPHA==（Clock Phase，时钟相位）定义四种工作模式：

| 模式 | CPOL | CPHA | SCLK空闲电平 | 采样边沿 |
|------|------|------|-------------|----------|
| ==Mode 0== | 0 | 0 | 低电平 | ==上升沿== |
| Mode 1 | 0 | 1 | 低电平 | 下降沿 |
| Mode 2 | 1 | 0 | 高电平 | 下降沿 |
| Mode 3 | 1 | 1 | 高电平 | 上升沿 |

> [!note] 常用模式
> 大多数 SPI 设备使用 ==Mode 0==（CPOL=0, CPHA=0）。LCD 驱动 IC（如 ST7789、ILI9341）通常也使用 Mode 0。

---

## 二、ESP32-S3的SPI控制器

### 2.1 SPI控制器资源

ESP32-S3 内置 ==3个 SPI 控制器==：

| 控制器 | 用途 | 说明 |
|--------|------|------|
| SPI0 | ==内部Flash== | 用于连接内部 Flash，不可用于外设 |
| SPI1 | ==内部Flash== | 用于连接内部 Flash，不可用于外设 |
| ==SPI2==（FSPI） | 通用 | 可自由使用，推荐外设通信 |
| ==SPI3==（VSPI） | 通用 | 可自由使用 |

> [!warning] SPI0/SPI1不可用
> SPI0 和 SPI1 已被 ESP32-S3 用于内部 Flash 存储器的访问，==不能用于驱动外部 SPI 设备==。用户可用的只有 SPI2 和 SPI3。

### 2.2 SPI引脚

ESP32-S3 的 SPI 引脚同样可以通过 GPIO 矩阵映射。正点原子开发板 LCD 接口默认引脚：

| 信号 | SPI2默认引脚 | 说明 |
|------|-------------|------|
| SCLK | GPIO_12 | SPI时钟 |
| MOSI | GPIO_11 | 主机输出 |
| MISO | GPIO_13 | 主机输入（LCD通常不需要） |
| CS | GPIO_10 | LCD片选 |
| DC | GPIO_8 | 数据/命令选择 |
| RST | GPIO_9 | LCD复位 |
| BL | GPIO_7 | 背光控制 |

> [!note] DC引脚
> DC（Data/Command）引脚不是标准 SPI 信号，但 LCD 驱动需要它来区分发送的是命令还是数据：
> - DC = 0：发送命令
> - DC = 1：发送数据

---

## 三、LCD驱动IC介绍

### 3.1 常见LCD驱动IC

| 驱动IC | 分辨率 | 颜色深度 | 接口 | 说明 |
|--------|--------|---------|------|------|
| ==ST7789== | 240x320 | 16位色 | SPI/并行 | 正点原子开发板常用 |
| ILI9341 | 240x320 | 16位色 | SPI/并行 | 经典驱动IC |
| ILI9488 | 320x480 | 16位色 | SPI/并行 | 更大尺寸 |
| ST7735 | 128x160 | 16位色 | SPI | 小尺寸LCD |

### 3.2 16位色（RGB565）

LCD 使用 ==RGB565== 格式表示颜色，每个像素占 2 字节（16位）：

```
| R(5位) | G(6位) | B(5位) |
  bit15~11  bit10~5  bit4~0
```

常用颜色定义：

```c
#define LCD_COLOR_WHITE   0xFFFF
#define LCD_COLOR_BLACK   0x0000
#define LCD_COLOR_RED     0xF800
#define LCD_COLOR_GREEN   0x07E0
#define LCD_COLOR_BLUE    0x001F
#define LCD_COLOR_YELLOW  0xFFE0
#define LCD_COLOR_CYAN    0x07FF
#define LCD_COLOR_MAGENTA 0xF81F
```

---

## 四、关键API函数

### 4.1 初始化SPI总线

```c
#include "driver/spi_master.h"

spi_device_handle_t lcd_spi;

spi_bus_config_t bus_config = {
    .mosi_io_num = GPIO_NUM_11,       /* MOSI引脚 */
    .miso_io_num = GPIO_NUM_13,       /* MISO引脚 */
    .sclk_io_num = GPIO_NUM_12,       /* SCLK引脚 */
    .quadwp_io_num = -1,              /* 不使用WP */
    .quadhd_io_num = -1,              /* 不使用HD */
    .max_transfer_sz = 320 * 240 * 2, /* 最大传输大小 */
};

esp_err_t ret = spi_bus_initialize(SPI2_HOST, &bus_config, SPI_DMA_CH_AUTO);
```

> [!tip] DMA传输
> `SPI_DMA_CH_AUTO` 让系统自动分配 DMA 通道，可以显著提高 SPI 传输效率，特别是在传输大量数据（如全屏刷新）时。

### 4.2 添加SPI设备

```c
spi_device_interface_config_t dev_config = {
    .clock_speed_hz = 40 * 1000 * 1000,  /* 40MHz时钟 */
    .mode = 0,                            /* SPI Mode 0 */
    .spics_io_num = GPIO_NUM_10,          /* CS引脚 */
    .queue_size = 7,                      /* 传输队列大小 */
    .flags = SPI_DEVICE_HALFDUPLEX,       /* 半双工模式 */
};

ret = spi_bus_add_device(SPI2_HOST, &dev_config, &lcd_spi);
```

### 4.3 同步传输

```c
esp_err_t spi_device_transmit(
    spi_device_handle_t handle,     /* SPI设备句柄 */
    spi_transaction_t *trans_desc   /* 传输描述符 */
);
```

`spi_transaction_t` 结构体关键字段：

```c
typedef struct {
    uint32_t flags;              /* 传输标志 */
    uint16_t cmd;                /* 命令（0~16位） */
    uint64_t addr;               /* 地址（0~32位） */
    size_t length;               /* 总传输位数 */
    size_t rxlength;             /* 接收数据位数 */
    const void *tx_buffer;       /* 发送缓冲区 */
    void *rx_buffer;             /* 接收缓冲区 */
    /* ... 其他字段 ... */
} spi_transaction_t;
```

### 4.4 异步传输（队列传输）

```c
/* 将传输加入队列（非阻塞） */
esp_err_t spi_device_queue_trans(
    spi_device_handle_t handle,
    spi_transaction_t *trans_desc,
    TickType_t ticks_to_wait
);

/* 等待传输完成并获取结果 */
esp_err_t spi_device_get_trans_result(
    spi_device_handle_t handle,
    spi_transaction_t **trans_desc,
    TickType_t ticks_to_wait
);
```

> [!tip] 异步传输优势
> 异步传输允许在 SPI 传输进行的同时执行其他任务，适合需要高刷新率的 GUI 应用。通过维护多个传输描述符，可以实现==双缓冲==甚至==多缓冲==机制。

### 4.5 释放SPI总线

```c
esp_err_t spi_bus_free(spi_host_device_t host_id);
```

> [!warning] 释放顺序
> 必须先移除所有设备（`spi_bus_remove_device()`），然后才能释放总线（`spi_bus_free()`）。

---

## 五、代码示例：SPI LCD显示彩色文字和图形

### 5.1 LCD驱动头文件（lcd.h）

```c
#ifndef __LCD_H
#define __LCD_H

#include "driver/spi_master.h"

/* LCD尺寸 */
#define LCD_WIDTH   240
#define LCD_HEIGHT  320

/* 颜色定义（RGB565） */
#define LCD_WHITE   0xFFFF
#define LCD_BLACK   0x0000
#define LCD_RED     0xF800
#define LCD_GREEN   0x07E0
#define LCD_BLUE    0x001F
#define LCD_YELLOW  0xFFE0

/* LCD引脚定义 */
#define LCD_CS_PIN   GPIO_NUM_10
#define LCD_DC_PIN   GPIO_NUM_8
#define LCD_RST_PIN  GPIO_NUM_9
#define LCD_BL_PIN   GPIO_NUM_7

esp_err_t lcd_init(void);
void lcd_clear(uint16_t color);
void lcd_draw_point(uint16_t x, uint16_t y, uint16_t color);
void lcd_fill(uint16_t x_start, uint16_t y_start,
              uint16_t x_end, uint16_t y_end, uint16_t color);
void lcd_show_char(uint16_t x, uint16_t y, char ch,
                   uint16_t fc, uint16_t bc, uint8_t size);
void lcd_show_string(uint16_t x, uint16_t y,
                     const char *str, uint16_t fc, uint16_t bc, uint8_t size);
void lcd_show_num(uint16_t x, uint16_t y,
                  uint32_t num, uint16_t fc, uint16_t bc, uint8_t len);

#endif
```

### 5.2 LCD驱动核心函数（lcd.c）

```c
#include "lcd.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"

static spi_device_handle_t g_spi_dev = NULL;

/**
 * @brief  LCD发送命令
 */
void lcd_write_cmd(uint8_t cmd)
{
    spi_transaction_t t = {0};
    gpio_set_level(LCD_DC_PIN, 0);  /* DC=0, 命令模式 */

    t.length = 8;                   /* 8位命令 */
    t.tx_buffer = &cmd;
    t.flags = SPI_TRANS_USE_TXDATA;
    spi_device_transmit(g_spi_dev, &t);
}

/**
 * @brief  LCD发送数据
 */
void lcd_write_data(uint8_t data)
{
    spi_transaction_t t = {0};
    gpio_set_level(LCD_DC_PIN, 1);  /* DC=1, 数据模式 */

    t.length = 8;                   /* 8位数据 */
    t.tx_buffer = &data;
    t.flags = SPI_TRANS_USE_TXDATA;
    spi_device_transmit(g_spi_dev, &t);
}

/**
 * @brief  LCD发送16位颜色数据
 */
void lcd_write_data_16bit(uint16_t data)
{
    spi_transaction_t t = {0};
    gpio_set_level(LCD_DC_PIN, 1);

    t.length = 16;
    t.tx_data[0] = data >> 8;
    t.tx_data[1] = data & 0xFF;
    t.flags = SPI_TRANS_USE_TXDATA;
    spi_device_transmit(g_spi_dev, &t);
}

/**
 * @brief  设置显示区域
 */
void lcd_set_window(uint16_t x_start, uint16_t y_start,
                    uint16_t x_end, uint16_t y_end)
{
    lcd_write_cmd(0x2A);  /* 列地址设置 */
    lcd_write_data_16bit(x_start);
    lcd_write_data_16bit(x_end);
    lcd_write_cmd(0x2B);  /* 行地址设置 */
    lcd_write_data_16bit(y_start);
    lcd_write_data_16bit(y_end);
    lcd_write_cmd(0x2C);  /* 写入显存 */
}

/**
 * @brief  清屏
 */
void lcd_clear(uint16_t color)
{
    uint16_t i;
    lcd_set_window(0, 0, LCD_WIDTH - 1, LCD_HEIGHT - 1);

    for (i = 0; i < LCD_WIDTH * LCD_HEIGHT; i++) {
        lcd_write_data_16bit(color);
    }
}

/**
 * @brief  画点
 */
void lcd_draw_point(uint16_t x, uint16_t y, uint16_t color)
{
    lcd_set_window(x, y, x, y);
    lcd_write_data_16bit(color);
}

/**
 * @brief  矩形填充
 */
void lcd_fill(uint16_t x_start, uint16_t y_start,
              uint16_t x_end, uint16_t y_end, uint16_t color)
{
    uint16_t i;
    lcd_set_window(x_start, y_start, x_end, y_end);

    for (i = 0; i < (x_end - x_start + 1) * (y_end - y_start + 1); i++) {
        lcd_write_data_16bit(color);
    }
}

/**
 * @brief  LCD初始化
 */
esp_err_t lcd_init(void)
{
    esp_err_t ret;

    /* 配置DC和RST为GPIO输出 */
    gpio_config_t io_conf = {
        .pin_bit_mask = (1ULL << LCD_DC_PIN) | (1ULL << LCD_RST_PIN)
                       | (1ULL << LCD_BL_PIN),
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&io_conf);

    /* 硬件复位 */
    gpio_set_level(LCD_RST_PIN, 0);
    vTaskDelay(pdMS_TO_TICKS(100));
    gpio_set_level(LCD_RST_PIN, 1);
    vTaskDelay(pdMS_TO_TICKS(100));

    /* 初始化SPI总线 */
    spi_bus_config_t bus_config = {
        .mosi_io_num = GPIO_NUM_11,
        .miso_io_num = -1,
        .sclk_io_num = GPIO_NUM_12,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
        .max_transfer_sz = LCD_WIDTH * LCD_HEIGHT * 2 + 10,
    };
    ret = spi_bus_initialize(SPI2_HOST, &bus_config, SPI_DMA_CH_AUTO);
    if (ret != ESP_OK) return ret;

    /* 添加SPI设备 */
    spi_device_interface_config_t dev_config = {
        .clock_speed_hz = 40 * 1000 * 1000,
        .mode = 0,
        .spics_io_num = LCD_CS_PIN,
        .queue_size = 7,
        .flags = SPI_DEVICE_HALFDUPLEX,
    };
    ret = spi_bus_add_device(SPI2_HOST, &dev_config, &g_spi_dev);
    if (ret != ESP_OK) return ret;

    /* ST7789初始化序列 */
    lcd_write_cmd(0x11);  /* 退出睡眠模式 */
    vTaskDelay(pdMS_TO_TICKS(120));

    lcd_write_cmd(0x36);  /* 内存数据访问控制 */
    lcd_write_data(0x00);

    lcd_write_cmd(0x3A);  /* 像素格式设置 */
    lcd_write_data(0x05);  /* 16位色 */

    lcd_write_cmd(0xB2);  /* 显示功能控制 */
    lcd_write_data(0x0C);
    lcd_write_data(0x0C);
    lcd_write_data(0x00);
    lcd_write_data(0x33);
    lcd_write_data(0x33);

    lcd_write_cmd(0xB7);  /* 门极控制 */
    lcd_write_data(0x35);

    lcd_write_cmd(0xBB);  /* VCOM设置 */
    lcd_write_data(0x19);

    lcd_write_cmd(0xC0);  /* LCM控制 */
    lcd_write_data(0x2C);

    lcd_write_cmd(0xC2);  /* VDV和VRH使能 */
    lcd_write_data(0x01);

    lcd_write_cmd(0xC3);  /* VRH设置 */
    lcd_write_data(0x12);

    lcd_write_cmd(0xC4);  /* VDV设置 */
    lcd_write_data(0x20);

    lcd_write_cmd(0xC6);  /* 帧率控制 */
    lcd_write_data(0x0F);

    lcd_write_cmd(0xD0);  /* 电源控制1 */
    lcd_write_data(0xA4);
    lcd_write_data(0xA1);

    lcd_write_cmd(0x21);  /* 显示反色关闭 */

    lcd_write_cmd(0x29);  /* 开启显示 */

    /* 开启背光 */
    gpio_set_level(LCD_BL_PIN, 1);

    /* 清屏 */
    lcd_clear(LCD_WHITE);

    return ESP_OK;
}
```

### 5.3 主程序（main.c）

```c
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lcd.h"

void app_main(void)
{
    /* 1. 初始化LCD */
    ESP_ERROR_CHECK(lcd_init());
    printf("LCD initialized!\r\n");

    /* 2. 清屏为白色 */
    lcd_clear(LCD_WHITE);

    /* 3. 绘制彩色矩形 */
    lcd_fill(10, 10, 110, 80, LCD_RED);     /* 红色矩形 */
    lcd_fill(120, 10, 220, 80, LCD_GREEN);   /* 绿色矩形 */
    lcd_fill(10, 90, 110, 160, LCD_BLUE);    /* 蓝色矩形 */
    lcd_fill(120, 90, 220, 160, LCD_YELLOW); /* 黄色矩形 */

    /* 4. 显示文字 */
    lcd_show_string(10, 180, "ESP32-S3 LCD", LCD_BLUE, LCD_WHITE, 16);
    lcd_show_string(10, 200, "SPI ST7789", LCD_RED, LCD_WHITE, 16);

    /* 5. 显示计数器 */
    uint32_t count = 0;
    char buf[32];

    while (1) {
        /* 清除计数器区域 */
        lcd_fill(10, 240, 220, 270, LCD_WHITE);
        /* 显示当前计数值 */
        lcd_show_string(10, 245, "Count: ", LCD_BLACK, LCD_WHITE, 16);
        lcd_show_num(82, 245, count, LCD_RED, LCD_WHITE, 6);
        count++;

        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
```

---

## 六、注意事项

> [!warning] SPI时钟速度
> SPI 时钟速度并非越高越好。过高的时钟速度可能导致信号完整性问题，特别是当连线较长时。建议：
> - 短连线（<10cm）：40MHz
> - 中等连线（10~30cm）：20MHz
> - 长连线（>30cm）：10MHz 或更低

> [!warning] DMA传输大小限制
> `max_transfer_sz` 设置的最大传输大小会影响全屏刷新的效率。对于 240x320 的 LCD，全屏数据量为 240 x 320 x 2 = ==153600字节==。确保该值设置正确，否则无法一次完成全屏刷新。

> [!important] 背光控制
> LCD 背光通常通过 PWM 控制（参见 [[18-硬件PWM]]），可以调节亮度。如果不需要 PWM 调光，直接用 GPIO 输出高电平开启背光即可。

> [!tip] 性能优化
> - 使用 ==DMA传输== 可以大幅提升刷新速度
> - 使用 ==SPI_TRANS_USE_TXDATA== 标志可以避免小数据传输时的缓冲区分配开销
> - 维护==帧缓冲区==在 RAM 中，一次性发送整帧数据，比逐像素发送效率高得多

---

## 七、总结

| 项目 | 内容 |
|------|------|
| 通信协议 | SPI（全双工、同步串行） |
| 可用控制器 | SPI2（FSPI）、SPI3（VSPI） |
| LCD驱动IC | ST7789（240x320, RGB565） |
| SPI模式 | Mode 0（CPOL=0, CPHA=0） |
| 关键API | `spi_bus_initialize()`, `spi_bus_add_device()`, `spi_device_transmit()` |
| 性能要点 | DMA传输、帧缓冲、时钟速度 |

---

**导航**

上一篇：[[21-IIC-OLED]] | 下一篇：[[23-RTC实时时钟]]
