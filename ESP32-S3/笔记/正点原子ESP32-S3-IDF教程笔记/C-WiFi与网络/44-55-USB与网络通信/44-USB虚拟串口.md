---
title: 第44章 USB虚拟串口
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - USB
  - CDC
  - 虚拟串口
aliases:
  - USB虚拟串口
  - USB CDC
  - Virtual COM Port
  - TinyUSB
---

# 第44章 USB虚拟串口（CDC）

## 概述

本章介绍如何使用ESP32-S3内置的 ==USB OTG控制器== 实现USB虚拟串口（CDC类）功能。ESP32-S3芯片内部集成了USB OTG Full-Speed控制器，可以直接通过USB接口与PC通信，无需外部USB转串口芯片（如CH340、CP2102）。

## 核心知识点

### 1. USB OTG概述

USB OTG（On-The-Go）是USB 2.0规范的扩展，允许设备在 ==主机（Host）== 和 ==设备（Device）== 两种角色之间切换：

| 角色 | 说明 | 示例 |
|------|------|------|
| Host（主机） | 控制总线，为设备提供电源 | PC、手机 |
| Device（设备） | 响应主机请求 | U盘、键盘、鼠标 |
| OTG | 可切换Host/Device角色 | 支持OTG的设备 |

> [!important] ESP32-S3 USB控制器
> ESP32-S3内置的USB OTG控制器支持 ==Full-Speed（12Mbps）== 模式，在本章中作为 ==USB Device== 使用。

### 2. USB CDC类

CDC（Communication Device Class）是USB标准设备类之一，用于 ==通信设备==：

```
USB CDC类层次：
+---------------------------+
|     USB CDC Class         |
+---------------------------+
|  ACM (Abstract Control    |  虚拟串口（最常用）
|  Model)                   |
+---------------------------+
|  ECM (Ethernet Control    |  USB以太网
|  Model)                   |
+---------------------------+
|  NCM (Network Control     |  USB网络
|  Model)                   |
+---------------------------+
```

本章使用的是 ==CDC-ACM（Abstract Control Model）== 子类，它将USB设备模拟为一个串口设备：

- PC端会识别为一个 ==COM口（Windows）== 或 ==/dev/ttyACMx（Linux）==
- 支持常用的串口操作：打开、关闭、读、写、设置波特率等
- ==无需安装额外驱动==（Windows 10+和Linux原生支持）

### 3. ESP32-S3 USB与物理串口的区别

| 特性 | USB虚拟串口 | 物理串口（UART） |
|------|------------|-----------------|
| 波特率 | 软件模拟，不影响实际速度 | 影响实际传输速度 |
| 最大速度 | USB Full-Speed: 12Mbps | 通常115200bps |
| 驱动需求 | 无需驱动（CDC类） | 需要USB转串口芯片驱动 |
| 硬件需求 | 仅需USB接口 | 需要USB转串口芯片 |
| 流控制 | 支持硬件流控制 | 取决于芯片 |
| 延迟 | 较低 | 取决于波特率 |

> [!tip] 速度优势
> USB虚拟串口的实际传输速度远超传统UART串口，==不受波特率限制==。即使在"9600波特率"设置下，实际传输速度也可以达到USB全速。

### 4. TinyUSB协议栈

ESP-IDF使用 ==TinyUSB== 作为USB协议栈，它是一个开源的、跨平台的USB设备/主机协议栈：

```
应用层
    |
    v
+------------------+
|   TinyUSB Stack  |
+------------------+
|  USB CDC Class   |
+------------------+
|  USB Core        |
+------------------+
|  USB DCD (DCD)   |  ESP32-S3 USB控制器驱动
+------------------+
    |
    v
  USB硬件
```

## 关键API函数

### TinyUSB配置

```c
#include "tinyusb.h"
#include "tusb_cdc.h"

/**
 * TinyUSB配置结构体
 */
typedef struct {
    bool external_phy;          /* 是否使用外部PHY */
    tusb_desc_device_t *descriptor;  /* 设备描述符 */
} tinyusb_config_t;
```

### TinyUSB驱动安装

```c
/**
 * @brief  安装TinyUSB驱动
 * @param  config: TinyUSB配置
 * @retval ESP_OK: 成功
 */
esp_err_t tinyusb_driver_install(const tinyusb_config_t *config);
```

### CDC数据收发

```c
#include "tusb_cdc.h"

/**
 * @brief  通过CDC虚拟串口写入数据
 * @param  itf: CDC接口号
 * @param  buf: 数据缓冲区
 * @param  size: 数据大小
 * @param  timeout_ms: 超时时间（ms）
 * @retval 实际写入的字节数，<0表示错误
 */
int tinyusb_cdc_write(uint8_t itf, const uint8_t *buf,
                       size_t size, uint32_t timeout_ms);

/**
 * @brief  通过CDC虚拟串口读取数据
 * @param  itf: CDC接口号
 * @param  buf: 接收缓冲区
 * @param  size: 缓冲区大小
 * @param  timeout_ms: 超时时间（ms）
 * @retval 实际读取的字节数，<0表示错误
 */
int tinyusb_cdc_read(uint8_t itf, uint8_t *buf,
                      size_t size, uint32_t timeout_ms);

/**
 * @brief  获取CDC接口可读数据量
 * @param  itf: CDC接口号
 * @retval 可读字节数
 */
size_t tinyusb_cdc_readable(uint8_t itf);

/**
 * @brief  获取CDC接口可写空间
 * @param  itf: CDC接口号
 * @retval 可写字节数
 */
size_t tinyusb_cdc_write_available(uint8_t itf);

/**
 * @brief  注册CDC接收回调函数
 * @param  itf: CDC接口号
 * @param  callback: 回调函数
 * @param  arg: 用户参数
 */
void tinyusb_cdc_rx_callback(uint8_t itf,
                              cdc_rx_callback_t callback,
                              void *arg);
```

## 代码示例

### USB CDC虚拟串口通信

```c
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "tinyusb.h"
#include "tusb_cdc.h"

static const char *TAG = "USB_CDC";

#define CDC_RX_BUF_SIZE 256

/* CDC接收回调 */
static void cdc_rx_callback(int itf, cdc_rx_callback_event_t event)
{
    if (event == CDC_RX_AVAILABLE)
    {
        /* 通知任务有数据可读 */
        xTaskNotifyGive(cdc_task_handle);
    }
}

/**
 * @brief  USB CDC初始化
 */
void usb_cdc_init(void)
{
    /* TinyUSB配置 */
    tinyusb_config_t tusb_cfg = {
        .external_phy = false,  /* 使用内部PHY */
    };

    /* 安装TinyUSB驱动 */
    ESP_ERROR_CHECK(tinyusb_driver_install(&tusb_cfg));

    /* 初始化CDC接口 */
    tinyusb_config_cdc_t cdc_cfg = {
        .usb_dev = TINYUSB_USBDEV_0,
        .cdc_port = 0,
        .rx_endpoint = 0x81,
        .tx_endpoint = 0x01,
        .rx_buffer_size = CDC_RX_BUF_SIZE,
        .tx_buffer_size = CDC_RX_BUF_SIZE,
    };

    ESP_ERROR_CHECK(tusb_cdc_init(&cdc_cfg));

    /* 注册接收回调 */
    tinyusb_cdc_rx_callback(0, cdc_rx_callback, NULL);

    ESP_LOGI(TAG, "USB CDC 虚拟串口初始化完成");
}

/**
 * @brief  USB CDC通信任务
 */
void cdc_task(void *pvParameters)
{
    uint8_t rx_buf[CDC_RX_BUF_SIZE];

    while (1)
    {
        /* 等待数据到达 */
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);

        /* 读取数据 */
        int len = tinyusb_cdc_read(0, rx_buf,
                                    sizeof(rx_buf), 100);
        if (len > 0)
        {
            /* 回显接收到的数据 */
            tinyusb_cdc_write(0, rx_buf, len, 100);

            ESP_LOGI(TAG, "收到 %d 字节: %.*s",
                     len, len, rx_buf);
        }
    }
}

void app_main(void)
{
    /* 初始化USB CDC */
    usb_cdc_init();

    /* 创建CDC通信任务 */
    xTaskCreate(cdc_task, "cdc_task", 4096,
                NULL, 5, NULL);
}
```

## 注意事项

> [!warning] 硬件连接
> - ESP32-S3的USB D+和D-引脚必须正确连接到USB接口
- 正点原子开发板上USB接口已经连接好，无需额外接线
- 使用 ==Type-C== 或 ==Micro-USB== 数据线（必须支持数据传输，不能只用充电线）

> [!warning] menuconfig配置
> - 使用USB功能前，需要在 `idf.py menuconfig` 中启用相关选项：
  - `Component config` -> `ESP32-S3 specific` -> `USB OTG` -> 选择 `USB OTG (USB_D+ and USB_D- pins)`
  - `Component config` -> `TinyUSB` -> 启用CDC类

> [!tip] 调试用途
> - USB CDC虚拟串口可以作为 ==调试输出== 使用，替代UART串口
- 优点：无需额外硬件，速度更快
- 缺点：占用USB接口，无法同时用于其他USB功能（如下载程序时可能冲突）

> [!note] 与下载功能的关系
> - ESP32-S3的USB接口同时用于 ==程序下载== 和 ==CDC通信==
- 下载程序时CDC功能会暂时不可用
- 下载完成后CDC功能自动恢复

> [!important] 多CDC接口
> - TinyUSB支持 ==多个CDC接口== 同时工作
- 可以同时创建多个虚拟串口
- 每个接口有独立的端点和缓冲区

## 相关链接

- [[43-视频播放器]] - 视频播放器（上一章）
- [[45-Flash模拟U盘]] - Flash模拟U盘（下一章）

---

> 上一篇：[[43-视频播放器]] | 下一篇：[[45-Flash模拟U盘]]
