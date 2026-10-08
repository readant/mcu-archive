---
title: 第19章 IIC驱动XL9555 IO扩展芯片
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - I2C
  - XL9555
  - IO扩展
aliases:
  - IIC驱动XL9555
  - I2C IO扩展
  - 第19章
---

# 第19章 IIC驱动XL9555 IO扩展芯片

## 概述

本章介绍如何使用 ESP32-S3 的 I2C 接口驱动 XL9555 IO 扩展芯片，实现对开发板上 LED 和按键的控制。XL9555 是一款通过 I2C 总线控制的 16 位 IO 扩展芯片，在正点原子 ESP32-S3 开发板上用于扩展 GPIO 资源。

> [!note] 前置知识
> 学习本章前，建议先了解 [[18-硬件PWM]] 中 GPIO 的基本操作，以及 I2C 通信协议的基础知识。

---

## 一、I2C协议基础

### 1.1 I2C总线简介

I2C（Inter-Integrated Circuit）是由 Philips 公司（现 NXP）开发的一种==半双工==、==同步==串行总线协议。它只需要两根信号线：

| 信号线 | 说明 |
|--------|------|
| SCL（Serial Clock Line） | 时钟线，由主机控制 |
| SDA（Serial Data Line） | 数据线，双向传输 |

### 1.2 I2C协议时序

#### 起始条件（Start Condition）

当 SCL 为高电平时，SDA 由高电平跳变为低电平，表示一次通信的开始。

```
     ___     ___
SCL     \___/   \___
     _______
SDA       \_______
    ^起始条件
```

#### 停止条件（Stop Condition）

当 SCL 为高电平时，SDA 由低电平跳变为高电平，表示一次通信的结束。

```
     ___     ___
SCL     \___/   \___
         _________
SDA  ___/
            ^停止条件
```

#### 数据有效性

- SCL 为==高电平==期间，SDA 上的数据必须保持==稳定==（有效）
- SCL 为==低电平==期间，SDA 上的数据可以==改变==

#### 应答信号（ACK/NACK）

每个字节（8位）传输完成后，接收方在第 9 个时钟周期发送一个应答位：

- **ACK（应答）**：SDA 拉低，表示数据已成功接收
- **NACK（非应答）**：SDA 保持高，表示未收到数据或通信结束

### 1.3 I2C寻址方式

I2C 使用 ==7位地址 + 1位读写位== 的寻址方式：

```
|  A6  |  A5  |  A4  |  A3  |  A2  |  A1  |  A0  | R/W |
|<----------------- 设备地址 ---------------->|<- 读写 ->|
```

- **R/W = 0**：主机写操作
- **R/W = 1**：主机读操作

> [!tip] 地址计算
> 实际发送的第一个字节 = `(设备7位地址 << 1) | R/W位`

---

## 二、ESP32-S3的I2C控制器

ESP32-S3 内置 ==2个 I2C 控制器==（I2C0 和 I2C1），支持：

- 主机模式（Master）和从机模式（Slave）
- 标准模式（100 kbps）
- 快速模式（400 kbps）
- 快速模式+（1 Mbps）
- 支持 7 位和 10 位寻址

> [!important] I2C引脚选择
> ESP32-S3 的 I2C 引脚可以通过 GPIO 矩阵映射到任意可用的 GPIO 上，但建议参考开发板原理图选择合适的引脚。正点原子开发板默认使用：
> - I2C0_SDA: GPIO_1
> - I2C0_SCL: GPIO_2

---

## 三、XL9555 IO扩展芯片

### 3.1 芯片简介

XL9555 是一款 ==16位== 远程 I/O 扩展器，通过 I2C 总线与主控通信：

| 特性 | 说明 |
|------|------|
| IO数量 | 16个（P00~P07, P10~P17） |
| 供电电压 | 2.3V ~ 5.5V |
| I2C地址 | 0x20 ~ 0x27（由A0/A1/A2引脚决定） |
| 最大时钟频率 | 400kHz（快速模式） |
| 工作电流 | 极低待机电流 |

### 3.2 XL9555寄存器

| 寄存器 | 地址 | 说明 |
|--------|------|------|
| 输入端口0 | 0x00 | 读取P00~P07的输入值 |
| 输入端口1 | 0x01 | 读取P10~P17的输入值 |
| 输出端口0 | 0x02 | 设置P00~P07的输出值 |
| 输出端口1 | 0x03 | 设置P10~P17的输出值 |
| 极性反转0 | 0x04 | 反转P00~P07输入极性 |
| 极性反转1 | 0x05 | 反转P10~P17输入极性 |
| 配置端口0 | 0x06 | 配置P00~P07方向（0=输出，1=输入） |
| 配置端口1 | 0x07 | 配置P10~P17方向（0=输出，1=输入） |

### 3.3 开发板上的XL9555应用

在正点原子 ESP32-S3 开发板上：

- **LED** 连接在 XL9555 的 P0 端口（P00~P07）
- **按键** 连接在 XL9555 的 P1 端口（P10~P17）
- A0/A1/A2 均接地，因此 I2C 地址为 ==0x20==

---

## 四、关键API函数

### 4.1 创建I2C主机总线

```c
#include "driver/i2c_master.h"

i2c_master_bus_handle_t bus_handle;

i2c_master_bus_config_t bus_config = {
    .i2c_port = I2C_NUM_0,           // I2C端口号（I2C0或I2C1）
    .sda_io_num = GPIO_NUM_1,        // SDA引脚
    .scl_io_num = GPIO_NUM_2,        // SCL引脚
    .clk_source = I2C_CLK_SRC_DEFAULT,// 时钟源
    .glitch_ignore_cnt = 7,          // 毛刺滤波计数
    .flags.enable_internal_pullup = true, // 使能内部上拉
};

esp_err_t ret = i2c_new_master_bus(&bus_config, &bus_handle);
```

> [!tip] i2c_master_bus_config_t 重要字段
> - `i2c_port`：选择 I2C0 或 I2C1
> - `sda_io_num` / `scl_io_num`：SDA/SCL 引脚号
> - `flags.enable_internal_pullup`：ESP32-S3 内置上拉电阻（约 45kΩ），通常需要外接更强的上拉电阻（4.7kΩ）以确保稳定通信

### 4.2 主机发送数据

```c
esp_err_t i2c_master_transmit(
    i2c_master_bus_handle_t bus_handle,  // 总线句柄
    i2c_device_address_t address,         // 设备地址（7位）
    const uint8_t *write_buffer,          // 发送数据缓冲区
    size_t write_length,                  // 发送数据长度
    int xfer_timeout_ms                   // 超时时间（毫秒）
);
```

### 4.3 主机接收数据

```c
esp_err_t i2c_master_receive(
    i2c_master_bus_handle_t bus_handle,  // 总线句柄
    i2c_device_address_t address,         // 设备地址（7位）
    uint8_t *read_buffer,                 // 接收数据缓冲区
    size_t read_length,                   // 接收数据长度
    int xfer_timeout_ms                   // 超时时间（毫秒）
);
```

### 4.4 发送并接收

```c
esp_err_t i2c_master_transmit_receive(
    i2c_master_bus_handle_t bus_handle,  // 总线句柄
    i2c_device_address_t address,         // 设备地址（7位）
    const uint8_t *write_buffer,          // 发送数据缓冲区
    size_t write_length,                  // 发送数据长度
    uint8_t *read_buffer,                 // 接收数据缓冲区
    size_t read_length,                   // 接收数据长度
    int xfer_timeout_ms                   // 超时时间（毫秒）
);
```

### 4.5 删除I2C总线

```c
esp_err_t i2c_del_master_bus(i2c_master_bus_handle_t bus_handle);
```

> [!warning] 资源释放
> 在不再使用 I2C 总线时，务必调用 `i2c_del_master_bus()` 释放资源，否则可能导致内存泄漏。

---

## 五、代码示例：通过XL9555控制LED

### 5.1 XL9555驱动头文件（xl9555.h）

```c
#ifndef __XL9555_H
#define __XL9555_H

#include "driver/i2c_master.h"

#define XL9555_ADDR         0x20    /* XL9555 I2C地址（A0=A1=A2=GND） */

/* XL9555寄存器地址 */
#define XL9555_INPUT_PORT0  0x00
#define XL9555_INPUT_PORT1  0x01
#define XL9555_OUTPUT_PORT0 0x02
#define XL9555_OUTPUT_PORT1 0x03
#define XL9555_CONFIG_PORT0 0x06
#define XL9555_CONFIG_PORT1 0x07

/* LED引脚定义（P0端口） */
#define LED0_PIN    (1 << 0)  /* P00 */
#define LED1_PIN    (1 << 1)  /* P01 */
#define LED2_PIN    (1 << 2)  /* P02 */
#define LED3_PIN    (1 << 3)  /* P03 */

/* 按键引脚定义（P1端口） */
#define KEY0_PIN    (1 << 0)  /* P10 */
#define KEY1_PIN    (1 << 1)  /* P11 */
#define KEY2_PIN    (1 << 2)  /* P12 */
#define WKUP_PIN    (1 << 3)  /* P13 */

esp_err_t xl9555_init(i2c_master_bus_handle_t bus_handle);
esp_err_t xl9555_write_reg(uint8_t reg, uint8_t data);
esp_err_t xl9555_read_reg(uint8_t reg, uint8_t *data);
esp_err_t xl9555_pin_write(uint8_t pin, uint8_t val);

#endif
```

### 5.2 XL9555驱动源文件（xl9555.c）

```c
#include "xl9555.h"
#include <stdio.h>

static i2c_master_bus_handle_t g_i2c_bus = NULL;

/**
 * @brief  初始化XL9555
 * @param  bus_handle: I2C主机总线句柄
 * @retval ESP_OK: 成功; 其他: 失败
 */
esp_err_t xl9555_init(i2c_master_bus_handle_t bus_handle)
{
    esp_err_t ret;
    uint8_t reg_data;

    g_i2c_bus = bus_handle;

    /* 配置P0端口为输出（0x00 = 全部输出） */
    ret = xl9555_write_reg(XL9555_CONFIG_PORT0, 0x00);
    if (ret != ESP_OK) return ret;

    /* 配置P1端口为输入（0xFF = 全部输入） */
    ret = xl9555_write_reg(XL9555_CONFIG_PORT1, 0xFF);
    if (ret != ESP_OK) return ret;

    /* P0端口全部输出高电平（LED熄灭） */
    ret = xl9555_write_reg(XL9555_OUTPUT_PORT0, 0xFF);
    if (ret != ESP_OK) return ret;

    return ESP_OK;
}

/**
 * @brief  向XL9555指定寄存器写入数据
 */
esp_err_t xl9555_write_reg(uint8_t reg, uint8_t data)
{
    uint8_t write_buf[2] = {reg, data};
    return i2c_master_transmit(g_i2c_bus, XL9555_ADDR,
                               write_buf, 2, 1000);
}

/**
 * @brief  从XL9555指定寄存器读取数据
 */
esp_err_t xl9555_read_reg(uint8_t reg, uint8_t *data)
{
    esp_err_t ret;
    ret = i2c_master_transmit(g_i2c_bus, XL9555_ADDR,
                              &reg, 1, 1000);
    if (ret != ESP_OK) return ret;
    return i2c_master_receive(g_i2c_bus, XL9555_ADDR,
                              data, 1, 1000);
}

/**
 * @brief  控制XL9555单个引脚输出
 * @param  pin: 引脚掩码（如LED0_PIN）
 * @param  val: 0=低电平, 1=高电平
 */
esp_err_t xl9555_pin_write(uint8_t pin, uint8_t val)
{
    uint8_t reg_data;
    esp_err_t ret;

    ret = xl9555_read_reg(XL9555_OUTPUT_PORT0, &reg_data);
    if (ret != ESP_OK) return ret;

    if (val)
        reg_data |= pin;   /* 置高 */
    else
        reg_data &= ~pin;  /* 置低 */

    return xl9555_write_reg(XL9555_OUTPUT_PORT0, reg_data);
}
```

### 5.3 主程序（main.c）

```c
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/i2c_master.h"
#include "xl9555.h"

void app_main(void)
{
    i2c_master_bus_handle_t bus_handle;

    /* 1. 配置并创建I2C主机总线 */
    i2c_master_bus_config_t bus_config = {
        .i2c_port = I2C_NUM_0,
        .sda_io_num = GPIO_NUM_1,
        .scl_io_num = GPIO_NUM_2,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };

    ESP_ERROR_CHECK(i2c_new_master_bus(&bus_config, &bus_handle));

    /* 2. 初始化XL9555 */
    ESP_ERROR_CHECK(xl9555_init(bus_handle));
    printf("XL9555 initialized!\r\n");

    /* 3. LED闪烁控制 */
    uint8_t led_state = 0;
    while (1)
    {
        xl9555_pin_write(LED0_PIN, led_state);
        led_state = !led_state;
        vTaskDelay(pdMS_TO_TICKS(500));
    }
}
```

---

## 六、注意事项

> [!warning] I2C上拉电阻
> ESP32-S3 内部上拉电阻约为 45kΩ，对于标准 I2C 通信通常不够。建议在 SDA 和 SCL 线上各外接一个 ==4.7kΩ~10kΩ== 的上拉电阻到 VCC。

> [!warning] 总线速度与线长
> I2C 总线速度越高，允许的总线长度越短。在 400kHz 快速模式下，总线长度一般不宜超过 1 米。

> [!important] 地址冲突
> 如果总线上有多个 I2C 设备，确保每个设备的地址唯一。XL9555 的地址范围是 0x20~0x27，通过 A0/A1/A2 引脚配置。

> [!tip] 调试技巧
> 使用逻辑分析仪或示波器抓取 I2C 波形，可以快速定位通信问题。重点关注起始/停止条件、ACK/NACK 信号以及数据时序。

---

## 七、总结

| 项目 | 内容 |
|------|------|
| 通信协议 | I2C（半双工、同步串行） |
| 扩展芯片 | XL9555（16位IO） |
| I2C地址 | 0x20（A0=A1=A2=GND） |
| 应用场景 | LED控制、按键读取 |
| 关键API | `i2c_new_master_bus()`, `i2c_master_transmit()`, `i2c_master_receive()` |

---

**导航**

上一篇：[[18-硬件PWM]] | 下一篇：[[20-IIC-EEPROM]]
