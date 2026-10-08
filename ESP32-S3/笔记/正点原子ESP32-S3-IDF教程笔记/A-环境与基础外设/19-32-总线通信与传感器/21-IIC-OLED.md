---
title: 第21章 IIC驱动OLED显示屏
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - I2C
  - OLED
  - SSD1306
  - 显示屏
aliases:
  - IIC驱动OLED
  - SSD1306 OLED
  - 第21章
---

# 第21章 IIC驱动OLED显示屏

## 概述

本章介绍如何使用 ESP32-S3 的 I2C 接口驱动 SSD1306 控制的 OLED 显示屏。OLED（Organic Light-Emitting Diode）显示屏具有自发光、对比度高、响应速度快、视角广等优点，是嵌入式系统中常用的显示方案。

> [!note] 前置知识
> 本章基于 [[20-IIC-EEPROM]] 中的 I2C 通信基础，复用相同的 I2C 总线 API。同时需要了解字符取模的基本方法。

---

## 一、SSD1306 OLED控制器介绍

### 1.1 芯片特性

| 特性 | 说明 |
|------|------|
| 控制器 | SSD1306 |
| 分辨率 | ==128x64==（常见）/ 128x32 |
| 驱动方式 | 主动矩阵 OLED |
| 接口类型 | I2C / SPI（6800/8080并行） |
| 工作电压 | 1.65V ~ 3.3V（逻辑），最高 15V（OLED面板） |
| 颜色 | 单色（蓝色/白色/黄蓝双色） |
| I2C地址 | ==0x3C==（SA0=0）或 ==0x3D==（SA0=1） |

### 1.2 OLED显示原理

OLED 屏幕由 128 列 x 64 行的像素点阵组成。每个像素点对应一个 OLED 发光单元，通过控制每个单元的亮灭来显示图像。

> [!tip] OLED vs LCD
> - OLED ==自发光==，不需要背光，对比度更高
> - OLED ==响应速度更快==，适合动态显示
> - OLED ==视角更广==，几乎无视角限制
> - OLED 可能存在 ==烧屏== 问题（长时间显示静态内容）

---

## 二、显存（GDDRAM）结构

### 2.1 GDDRAM组织

SSD1306 的图形显示数据 RAM（GDDRAM）大小为 ==128 x 64 bit==，即 128 x 8 = 1024 字节。

GDDRAM 按==页（Page）==组织，共 8 页（Page0 ~ Page7），每页包含 128 个字节，每个字节的低 7 位对应一列中的 8 个像素行：

```
              列地址: 0                                127
              +--+--+--+--+--+--+--+--+     +--+--+--+--+--+
Page 0 (行0~7): |B0|B0|B0|B0|B0|B0|B0|B0| ... |B0|B0|B0|B0|B0|
              +--+--+--+--+--+--+--+--+     +--+--+--+--+--+
Page 1 (行8~15):|B1|B1|B1|B1|B1|B1|B1|B1| ... |B1|B1|B1|B1|B1|
              +--+--+--+--+--+--+--+--+     +--+--+--+--+--+
              ...                                     ...
Page 7 (行56~63):|B7|B7|B7|B7|B7|B7|B7|B7| ... |B7|B7|B7|B7|B7|
              +--+--+--+--+--+--+--+--+     +--+--+--+--+--+

每个字节:  bit7=行N, bit6=行N+1, ..., bit0=行N+7
```

### 2.2 页模式寻址

页模式（Page Addressing Mode）是最常用的寻址方式：

1. 设置起始页地址（0x00 ~ 0x07）
2. 设置起始列地址的低 4 位（0x00 ~ 0x0F）和高 4 位（0x10 ~ 0x1F）
3. 连续写入数据，列地址自动递增
4. 列地址到达 127 后回到 0，页地址不变

---

## 三、SSD1306初始化序列

SSD1306 的初始化需要发送一系列命令字节。以下是常用的初始化配置：

```c
/**
 * @brief  SSD1306初始化命令序列
 */
void ssd1306_init(i2c_master_bus_handle_t bus_handle)
{
    uint8_t cmd;

    /* 关闭显示 */
    cmd = 0xAE;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置时钟分频因子和振荡器频率 */
    cmd = 0xD5;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);
    cmd = 0x80;  /* 默认值 */
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置复用率（MUX Ratio） */
    cmd = 0xA8;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);
    cmd = 0x3F;  /* 64行（128x64） */
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置显示偏移 */
    cmd = 0xD3;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);
    cmd = 0x00;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置起始行 */
    cmd = 0x40 | 0x00;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置电荷泵 */
    cmd = 0x8D;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);
    cmd = 0x14;  /* 使能内部电荷泵 */
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置内存地址模式 */
    cmd = 0x20;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);
    cmd = 0x02;  /* 页地址模式 */
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置段映射 */
    cmd = 0xA1;  /* 列地址127映射到SEG0 */
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置COM扫描方向 */
    cmd = 0xC8;  /* 从COM63到COM0扫描 */
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置COM引脚硬件配置 */
    cmd = 0xDA;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);
    cmd = 0x12;  /* 交替COM引脚配置 */
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置对比度 */
    cmd = 0x81;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);
    cmd = 0xCF;  /* 对比度值 */
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 使能整个显示（跟随RAM内容） */
    cmd = 0xA4;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 设置显示模式：正常/反色 */
    cmd = 0xA6;  /* 正常模式 */
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);

    /* 开启显示 */
    cmd = 0xAF;
    i2c_master_transmit(bus_handle, OLED_ADDR, &cmd, 1, 100);
}
```

---

## 四、I2C通信协议（SSD1306专用）

SSD1306 的 I2C 通信格式：

```
控制字节格式:
| Co | D/C# | A5 | A4 | A3 | A2 | A1 | A0 |
|  0 |  0   | 0  | 0  | 0  | 0  | 0  | 0  |  => 命令模式（后续为命令字节）
|  0 |  1   | 0  | 0  | 0  | 0  | 0  | 0  |  => 数据模式（后续为数据字节）

完整传输格式:
[S] [设备地址+W] [ACK] [控制字节] [ACK] [数据/命令] [ACK] ... [P]
```

- **Co = 0**：后续字节为单个命令/数据
- **D/C# = 0**：命令模式
- **D/C# = 1**：数据模式

---

## 五、字符取模方法

### 5.1 取模原理

OLED 显示字符需要将字符的点阵数据预先存储。常用取模软件（如 PCtoLCD2002）可以将字符转换为字节数组。

### 5.2 取模参数设置

| 参数 | 推荐设置 |
|------|----------|
| 取模方式 | ==列行式==（逐列式） |
| 字体大小 | 16x16（中文字符）/ 6x8 或 8x16（ASCII字符） |
| 输出格式 | C语言数组 |
| 取模方向 | 从左到右，从上到下 |

### 5.3 字模数据示例（ASCII 8x16）

```c
/* ASCII字符集 8x16 字模（部分） */
const uint8_t ascii_8x16[][16] = {
    /* ' ' (空格) */
    {0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,
     0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00},
    /* '0' */
    {0x00,0xE0,0x10,0x08,0x08,0x10,0xE0,0x00,
     0x0F,0x10,0x20,0x20,0x20,0x10,0x0F,0x00},
    /* 'A' */
    {0x00,0x00,0xC0,0x38,0xE0,0x00,0x00,0x00,
     0x20,0x3C,0x23,0x02,0x02,0x27,0x38,0x20},
    /* 更多字符... */
};
```

---

## 六、关键API函数

### 6.1 I2C API（复用）

| API函数 | 说明 |
|---------|------|
| `i2c_new_master_bus()` | 创建I2C主机总线 |
| `i2c_master_transmit()` | 发送命令/数据 |
| `i2c_master_receive()` | 接收数据 |
| `i2c_del_master_bus()` | 删除总线 |

### 6.2 SSD1306驱动函数

```c
/**
 * @brief  OLED写命令
 */
void oled_write_cmd(uint8_t cmd)
{
    uint8_t buf[2] = {0x00, cmd};  /* 控制字节0x00 = 命令模式 */
    i2c_master_transmit(g_i2c_bus, OLED_ADDR, buf, 2, 100);
}

/**
 * @brief  OLED写数据
 */
void oled_write_data(uint8_t data)
{
    uint8_t buf[2] = {0x40, data};  /* 控制字节0x40 = 数据模式 */
    i2c_master_transmit(g_i2c_bus, OLED_ADDR, buf, 2, 100);
}

/**
 * @brief  设置光标位置
 * @param  x: 列坐标（0~127）
 * @param  y: 页坐标（0~7）
 */
void oled_set_pos(uint8_t x, uint8_t y)
{
    oled_write_cmd(0xB0 + y);            /* 设置页地址 */
    oled_write_cmd(x & 0x0F);            /* 设置列低4位 */
    oled_write_cmd(0x10 | (x >> 4));     /* 设置列高4位 */
}

/**
 * @brief  清屏
 */
void oled_clear(void)
{
    uint8_t i, n;
    for (i = 0; i < 8; i++) {
        oled_set_pos(0, i);
        for (n = 0; n < 128; n++) {
            oled_write_data(0x00);
        }
    }
}

/**
 * @brief  显示一个ASCII字符（8x16）
 * @param  ch: 字符
 * @param  x: 列坐标
 * @param  y: 页坐标
 */
void oled_show_char(uint8_t ch, uint8_t x, uint8_t y)
{
    uint8_t i;
    oled_set_pos(x, y);
    for (i = 0; i < 8; i++) {
        oled_write_data(ascii_8x16[ch - ' '][i]);
    }
    oled_set_pos(x, y + 1);
    for (i = 0; i < 8; i++) {
        oled_write_data(ascii_8x16[ch - ' '][i + 8]);
    }
}

/**
 * @brief  显示字符串
 * @param  str: 字符串
 * @param  x: 起始列坐标
 * @param  y: 起始页坐标
 */
void oled_show_string(const char *str, uint8_t x, uint8_t y)
{
    while (*str != '\0') {
        oled_show_char(*str, x, y);
        x += 8;
        if (x > 120) {
            x = 0;
            y += 2;
        }
        str++;
    }
}

/**
 * @brief  显示数字
 * @param  num: 数字
 * @param  x: 起始列坐标
 * @param  y: 起始页坐标
 * @param  len: 数字位数
 */
void oled_show_num(uint32_t num, uint8_t x, uint8_t y, uint8_t len)
{
    uint8_t buf[12];
    uint8_t i;

    for (i = 0; i < len; i++) {
        buf[len - 1 - i] = num % 10 + '0';
        num /= 10;
    }
    buf[len] = '\0';
    oled_show_string((char *)buf, x, y);
}
```

---

## 七、代码示例：OLED显示字符串和数字

```c
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/i2c_master.h"
#include "oled.h"

void app_main(void)
{
    i2c_master_bus_handle_t bus_handle;

    /* 1. 创建I2C总线 */
    i2c_master_bus_config_t bus_config = {
        .i2c_port = I2C_NUM_0,
        .sda_io_num = GPIO_NUM_1,
        .scl_io_num = GPIO_NUM_2,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };
    ESP_ERROR_CHECK(i2c_new_master_bus(&bus_config, &bus_handle));

    /* 2. 初始化OLED */
    oled_init(bus_handle);
    oled_clear();

    /* 3. 显示字符串 */
    oled_show_string("ESP32-S3", 0, 0);
    oled_show_string("OLED Test", 0, 2);

    /* 4. 显示数字（计数器） */
    uint32_t count = 0;
    char buf[32];

    while (1) {
        /* 更新计数器显示 */
        oled_show_string("Count:     ", 0, 4);
        oled_show_num(count, 56, 4, 6);
        count++;

        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
```

---

## 八、注意事项

> [!warning] I2C地址确认
> SSD1306 的 I2C 地址由 SA0 引脚决定。正点原子开发板上的 OLED 模块地址通常为 ==0x3C==。如果通信失败，请先确认地址是否正确。

> [!warning] 刷新率限制
> I2C 通信速度有限（通常 400kHz），全屏刷新 128x64 像素需要传输 1024 字节数据。如果刷新率要求较高，建议使用 ==SPI 接口== 的 OLED 模块（参见 [[22-SPI-LCD]]）。

> [!tip] 显存缓冲优化
> 实际开发中，建议在 RAM 中维护一个完整的显存缓冲区（1024字节），先在缓冲区中完成所有绘制操作，然后一次性发送到 OLED，这样可以减少 I2C 通信次数，显著提高刷新效率。

> [!important] 字模数据存储
> 中文字库（16x16）每个字符需要 32 字节，完整的 GB2312 字库（6763个汉字）需要约 200KB 空间。ESP32-S3 有足够的 Flash 空间，但建议只存储需要的字符，或使用外部 Flash 存储。

---

## 九、总结

| 项目 | 内容 |
|------|------|
| 显示控制器 | SSD1306 |
| 分辨率 | 128x64 |
| 接口 | I2C |
| I2C地址 | 0x3C |
| 显存大小 | 1024字节（128x8页） |
| 寻址模式 | 页地址模式 |
| 关键要点 | 控制字节区分命令/数据、字模取模、显存缓冲优化 |

---

**导航**

上一篇：[[20-IIC-EEPROM]] | 下一篇：[[22-SPI-LCD]]
