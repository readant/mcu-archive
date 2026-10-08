---
title: 第20章 IIC驱动EEPROM（AT24C02）
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - I2C
  - EEPROM
  - AT24C02
aliases:
  - IIC驱动EEPROM
  - AT24C02
  - 第20章
---

# 第20章 IIC驱动EEPROM（AT24C02）

## 概述

本章介绍如何使用 ESP32-S3 的 I2C 接口驱动 AT24C02 EEPROM 芯片，实现数据的掉电保存。EEPROM（Electrically Erasable Programmable Read-Only Memory）是一种==非易失性==存储器，断电后数据不会丢失，非常适合存储系统配置参数、校准数据等需要持久保存的信息。

> [!note] 前置知识
> 本章基于 [[19-IIC-EXIO]] 中介绍的 I2C 通信基础，复用相同的 I2C 总线 API。请确保已掌握 I2C 协议的基本时序和 ESP-IDF 的 I2C 驱动使用方法。

---

## 一、AT24C02 EEPROM介绍

### 1.1 芯片特性

| 特性 | 说明 |
|------|------|
| 存储容量 | ==256字节==（2Kbit） |
| 接口类型 | I2C |
| 工作电压 | 1.8V ~ 5.5V |
| 最大时钟频率 | 400kHz（快速模式） |
| 写入寿命 | ==100万次== |
| 数据保持时间 | 100年 |
| 页大小 | ==8字节==（页写模式） |
| I2C地址 | 0x50 ~ 0x57（由A0/A1/A2决定） |

### 1.2 内存组织

AT24C02 的 256 字节存储空间按地址 0x00 ~ 0xFF 编址：

```
地址:  0x00  0x01  0x02  ...  0x07 | 0x08  0x09  ...  0x0F | ... | 0xF8  ...  0xFF
       |<------- 第0页 --------->| |<------ 第1页 ---------->|     |<-- 第31页 ->|
       页大小 = 8字节，共 32 页
```

> [!important] 页边界对齐
> AT24C02 的页大小为 8 字节。在页写模式下，如果写入的数据跨越页边界，地址指针会==回卷到当前页的起始位置==，覆盖之前写入的数据。因此写入时必须注意页边界对齐。

---

## 二、EEPROM读写时序

### 2.1 字节写（Byte Write）

写入单个字节到指定地址：

```
主机发送: [S] [设备地址+W] [ACK] [字地址] [ACK] [数据] [ACK] [P]
```

时序说明：
1. 发送起始条件
2. 发送设备地址 + 写位（0x50 << 1 | 0 = 0xA0）
3. 发送目标字地址（0x00 ~ 0xFF）
4. 发送要写入的数据
5. 发送停止条件，芯片进入==写周期==（约 5ms）

### 2.2 页写（Page Write）

连续写入多个字节（不超过一页 = 8字节）：

```
主机发送: [S] [设备地址+W] [ACK] [起始字地址] [ACK] [数据0] [ACK] [数据1] [ACK] ... [数据N] [ACK] [P]
```

> [!warning] 页写限制
> - 单次页写最多写入 ==8字节==
- 写入地址超过页边界时，地址会回卷到当前页起始位置
- 每次页写后都需要等待写周期完成（约 5ms）

### 2.3 随机读（Random Read）

读取指定地址的单个字节：

```
主机发送:   [S] [设备地址+W] [ACK] [字地址] [ACK]
主机重发:   [Sr] [设备地址+R] [ACK]
从机返回:   [数据] [NACK] [P]
```

随机读实际上是==伪随机读==，需要先进行一次"空写"来设置要读取的地址，然后重新发起读操作。

### 2.4 顺序读（Sequential Read）

从当前地址开始连续读取多个字节：

```
主机发送:   [S] [设备地址+R] [ACK]
从机返回:   [数据0] [ACK] [数据1] [ACK] ... [数据N] [NACK] [P]
```

- 每收到一个字节后发送 ACK，芯片会自动将地址加 1 并发送下一个字节
- 地址到达 0xFF 后会回卷到 0x00
- 主机发送 NACK 后跟停止条件，结束读取

---

## 三、写入延迟与可靠性

### 3.1 写周期

AT24C02 在接收到停止条件后，会进入一个==内部写周期==：

- 写周期时间：==约 5ms==（最大 10ms）
- 在写周期期间，芯片==不响应==任何 I2C 通信（发送 NACK）

### 3.2 确认写入完成的方法

> [!important] 写入后必须等待
> 写入操作后，必须等待芯片完成内部写周期才能进行下一次操作。有以下几种方法：

**方法一：固定延时**

```c
vTaskDelay(pdMS_TO_TICKS(10)); /* 等待10ms，足够保守 */
```

**方法二：ACK轮询（推荐）**

```c
/**
 * @brief  等待EEPROM写入完成（ACK轮询法）
 * @param  bus_handle: I2C总线句柄
 * @param  dev_addr: 设备地址
 */
void eeprom_wait_write_complete(i2c_master_bus_handle_t bus_handle,
                                uint8_t dev_addr)
{
    uint8_t dummy = 0;
    esp_err_t ret;

    do {
        vTaskDelay(pdMS_TO_TICKS(1));
        /* 尝试发送设备地址，如果芯片返回ACK则写入完成 */
        ret = i2c_master_transmit(bus_handle, dev_addr,
                                  &dummy, 1, 10);
    } while (ret != ESP_OK);
}
```

> [!tip] ACK轮询的优势
> ACK 轮询法比固定延时更高效，因为它会在写入完成后立即继续执行，而不是总是等待最坏情况的时间。

---

## 四、关键API函数

本章复用 [[19-IIC-EXIO]] 中介绍的 I2C API：

| API函数 | 说明 |
|---------|------|
| `i2c_new_master_bus()` | 创建I2C主机总线 |
| `i2c_master_transmit()` | 主机发送（用于写入） |
| `i2c_master_receive()` | 主机接收（用于读取） |
| `i2c_master_transmit_receive()` | 发送并接收 |
| `i2c_del_master_bus()` | 删除总线 |

---

## 五、代码示例：EEPROM写入与读出验证

### 5.1 AT24C02驱动头文件（at24c02.h）

```c
#ifndef __AT24C02_H
#define __AT24C02_H

#include "driver/i2c_master.h"

#define AT24C02_ADDR       0x50    /* AT24C02 I2C地址 */
#define AT24C02_PAGE_SIZE  8       /* 页大小：8字节 */
#define AT24C02_SIZE       256     /* 总容量：256字节 */

esp_err_t at24c02_init(i2c_master_bus_handle_t bus_handle);
esp_err_t at24c02_write_byte(uint8_t addr, uint8_t data);
esp_err_t at24c02_read_byte(uint8_t addr, uint8_t *data);
esp_err_t at24c02_write_page(uint8_t addr, uint8_t *data, uint16_t len);
esp_err_t at24c02_read(uint8_t addr, uint8_t *data, uint16_t len);
void at24c02_wait_idle(void);

#endif
```

### 5.2 AT24C02驱动源文件（at24c02.c）

```c
#include "at24c02.h"
#include <string.h>

static i2c_master_bus_handle_t g_i2c_bus = NULL;

/**
 * @brief  初始化AT24C02
 */
esp_err_t at24c02_init(i2c_master_bus_handle_t bus_handle)
{
    g_i2c_bus = bus_handle;
    return ESP_OK;
}

/**
 * @brief  等待EEPROM空闲（ACK轮询）
 */
void at24c02_wait_idle(void)
{
    uint8_t dummy = 0;
    esp_err_t ret;

    do {
        vTaskDelay(pdMS_TO_TICKS(1));
        ret = i2c_master_transmit(g_i2c_bus, AT24C02_ADDR,
                                  &dummy, 1, 10);
    } while (ret != ESP_OK);
}

/**
 * @brief  写入单个字节
 * @param  addr: 目标地址（0x00 ~ 0xFF）
 * @param  data: 要写入的数据
 */
esp_err_t at24c02_write_byte(uint8_t addr, uint8_t data)
{
    esp_err_t ret;
    uint8_t write_buf[2] = {addr, data};

    ret = i2c_master_transmit(g_i2c_bus, AT24C02_ADDR,
                              write_buf, 2, 1000);
    if (ret != ESP_OK) return ret;

    at24c02_wait_idle();  /* 等待写入完成 */
    return ESP_OK;
}

/**
 * @brief  读取单个字节
 * @param  addr: 目标地址（0x00 ~ 0xFF）
 * @param  data: 读取到的数据
 */
esp_err_t at24c02_read_byte(uint8_t addr, uint8_t *data)
{
    esp_err_t ret;

    /* 发送要读取的地址 */
    ret = i2c_master_transmit(g_i2c_bus, AT24C02_ADDR,
                              &addr, 1, 1000);
    if (ret != ESP_OK) return ret;

    /* 读取一个字节 */
    return i2c_master_receive(g_i2c_bus, AT24C02_ADDR,
                              data, 1, 1000);
}

/**
 * @brief  页写入（不超过8字节，不跨页）
 * @param  addr: 起始地址
 * @param  data: 数据缓冲区
 * @param  len:  数据长度（最大8字节）
 */
esp_err_t at24c02_write_page(uint8_t addr, uint8_t *data, uint16_t len)
{
    esp_err_t ret;
    uint8_t write_buf[AT24C02_PAGE_SIZE + 1];

    if (len > AT24C02_PAGE_SIZE) return ESP_ERR_INVALID_ARG;

    write_buf[0] = addr;
    memcpy(&write_buf[1], data, len);

    ret = i2c_master_transmit(g_i2c_bus, AT24C02_ADDR,
                              write_buf, len + 1, 1000);
    if (ret != ESP_OK) return ret;

    at24c02_wait_idle();
    return ESP_OK;
}

/**
 * @brief  连续读取多个字节
 * @param  addr: 起始地址
 * @param  data: 数据缓冲区
 * @param  len:  读取长度
 */
esp_err_t at24c02_read(uint8_t addr, uint8_t *data, uint16_t len)
{
    esp_err_t ret;

    /* 发送起始地址 */
    ret = i2c_master_transmit(g_i2c_bus, AT24C02_ADDR,
                              &addr, 1, 1000);
    if (ret != ESP_OK) return ret;

    /* 连续读取 */
    return i2c_master_receive(g_i2c_bus, AT24C02_ADDR,
                              data, len, 1000);
}
```

### 5.3 主程序（main.c）

```c
#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/i2c_master.h"
#include "at24c02.h"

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

    /* 2. 初始化AT24C02 */
    ESP_ERROR_CHECK(at24c02_init(bus_handle));
    printf("AT24C02 initialized!\r\n");

    /* 3. 写入测试数据 */
    uint8_t write_data[] = "HelloESP";
    esp_err_t ret = at24c02_write_page(0x00, write_data, 8);
    if (ret == ESP_OK) {
        printf("Write OK: %s\r\n", write_data);
    }

    /* 4. 读出数据并验证 */
    uint8_t read_data[8] = {0};
    ret = at24c02_read(0x00, read_data, 8);
    if (ret == ESP_OK) {
        printf("Read OK:  %s\r\n", read_data);
    }

    /* 5. 比较数据 */
    if (memcmp(write_data, read_data, 8) == 0) {
        printf("EEPROM verify PASSED!\r\n");
    } else {
        printf("EEPROM verify FAILED!\r\n");
    }

    /* 6. 单字节读写测试 */
    at24c02_write_byte(0x10, 0xAB);
    uint8_t val;
    at24c02_read_byte(0x10, &val);
    printf("Byte read from 0x10: 0x%02X\r\n", val);

    while (1) {
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
```

---

## 六、注意事项

> [!warning] 写入后必须等待
> 每次写入操作（字节写或页写）后，AT24C02 需要 ==5ms== 的写周期。在此期间芯片不会响应 I2C 通信。==如果不等待就立即进行下一次操作，将导致写入失败！==

> [!warning] 页边界问题
> AT24C02 的页大小为 8 字节。当写入的数据跨越页边界时，地址指针会回卷到当前页的起始地址，==覆盖之前写入的数据==。例如：
> - 从地址 0x05 开始写入 6 字节，实际只有 0x05~0x07（3字节）和 0x00~0x01（2字节）被写入，0x05~0x06 的数据被覆盖

> [!important] 写入寿命限制
> AT24C02 的写入寿命约为 ==100万次==。如果频繁写入同一个地址（如频繁保存配置），应考虑使用==磨损均衡==策略，或使用 Flash 模拟 EEPROM。

> [!tip] 跨页写入方法
> 如果需要写入的数据超过一页，需要将数据拆分成多个页写入操作，每次写入后等待写周期完成：

```c
/* 跨页写入示例 */
void at24c02_multi_page_write(uint8_t addr, uint8_t *data, uint16_t len)
{
    uint16_t offset = 0;
    uint8_t page_remain;

    while (offset < len)
    {
        /* 计算当前页剩余空间 */
        page_remain = AT24C02_PAGE_SIZE - (addr % AT24C02_PAGE_SIZE);
        uint16_t write_len = (len - offset < page_remain)
                             ? (len - offset) : page_remain;

        at24c02_write_page(addr, data + offset, write_len);

        addr += write_len;
        offset += write_len;
    }
}
```

---

## 七、总结

| 项目 | 内容 |
|------|------|
| 存储芯片 | AT24C02 |
| 存储容量 | 256字节 |
| 页大小 | 8字节 |
| I2C地址 | 0x50 |
| 写周期 | 约5ms |
| 写入寿命 | 100万次 |
| 关键要点 | 写入后等待、注意页边界 |

---

**导航**

上一篇：[[19-IIC-EXIO]] | 下一篇：[[21-IIC-OLED]]
