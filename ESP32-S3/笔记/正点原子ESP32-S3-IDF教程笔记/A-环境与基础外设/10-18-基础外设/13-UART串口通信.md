---
title: 第13章 UART串口通信
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - UART
  - 串口
  - 通信
aliases:
  - UART实验
  - 串口通信
  - 13-UART
---

# 第13章 UART串口通信

## 概述

本章是ESP32-S3学习中的==重要章节==，介绍UART（Universal Asynchronous Receiver/Transmitter，通用异步收发传输器）串口通信。UART是最常用的串行通信协议之一，广泛用于设备间的数据传输和调试信息输出。

## UART协议基础

### 通信参数

UART通信需要双方约定以下参数：

| 参数 | 说明 | 常用值 |
|------|------|--------|
| ==波特率==（Baud Rate） | 数据传输速率 | 9600, 115200, 921600 |
| ==数据位==（Data Bits） | 每帧数据的位数 | 5, 6, 7, 8（常用8位） |
| ==停止位==（Stop Bits） | 帧结束标志 | 1, 1.5, 2（常用1位） |
| ==校验位==（Parity） | 错误检测 | None, Even, Odd（常用None） |

### UART数据帧格式

```
空闲（高电平）→ 起始位（低）→ 数据位（LSB先发）→ 校验位（可选）→ 停止位（高）→ 空闲

示例（8N1格式）：
    ┌───┐ ┌──────────────────────────────────┐ ┌───┐
────┘ S └─┘ D0 D1 D2 D3 D4 D5 D6 D7        P └─┘ 1 └────
    起      │←────── 8位数据 ──────→│      校  停
    始      （低位在前，高位在后）      验  止
    位                              位  位
```

> [!tip] 常用配置 8N1
> ==8N1== 是最常见的UART配置，表示：8位数据位、无校验位、1位停止位。正点原子开发板默认使用 115200 波特率、8N1 格式。

## ESP32-S3的UART资源

ESP32-S3内置==3个UART控制器==：

| UART | 默认TX引脚 | 默认RX引脚 | 说明 |
|------|-----------|-----------|------|
| ==UART0== | GPIO43 | GPIO44 | ==默认用于日志输出== |
| UART1 | GPIO43 | GPIO44 | 通用串口 |
| UART2 | GPIO17 | GPIO18 | 通用串口 |

> [!warning] UART0的特殊性
> ==UART0是ESP32-S3的默认控制台串口==，系统启动信息和 `printf()` 输出都通过UART0发送。如果需要使用UART0进行自定义通信，需要注意与日志输出的冲突。可以通过 `menuconfig` 修改日志输出串口或关闭日志输出。

### 引脚分配

ESP32-S3的UART引脚可以通过GPIO矩阵重新映射到任意GPIO，但建议使用默认引脚以获得最佳性能。

## 数据收发模式

ESP32-S3的UART驱动支持以下几种数据收发模式：

| 模式 | 说明 | 适用场景 |
|------|------|---------|
| ==阻塞模式== | 发送/接收时阻塞等待完成 | 简单应用 |
| 非阻塞模式 | 立即返回，通过返回值判断状态 | 需要同时处理其他任务 |
| ==中断模式== | 接收数据触发中断 | 实时接收 |
| ==事件模式==（Event） | 通过事件队列通知 | 复杂通信场景 |

## 关键API函数

### uart_driver_install()

```c
/**
 * @brief 安装UART驱动
 * @param uart_num      UART端口号（UART_NUM_0/1/2）
 * @param rx_buffer_size 接收缓冲区大小（字节）
 * @param tx_buffer_size 发送缓冲区大小（字节），0表示不使用发送缓冲区
 * @param event_queue_size 事件队列大小，0表示不使用事件
 * @param event_queue   事件队列句柄指针
 * @param intr_alloc_flags  中断分配标志
 * @return              ESP_OK: 成功
 */
esp_err_t uart_driver_install(uart_port_t uart_num,
                               int rx_buffer_size,
                               int tx_buffer_size,
                               int event_queue_size,
                               QueueHandle_t *event_queue,
                               int intr_alloc_flags);
```

> [!note] 缓冲区大小选择
> - 接收缓冲区通常设置为 1024 或 2048 字节
- 发送缓冲区设为 0 时使用阻塞发送模式
- 事件队列大小设为 0 时禁用事件通知功能

### uart_param_config()

```c
/**
 * @brief 配置UART参数
 * @param uart_num  UART端口号
 * @param param     UART配置参数结构体指针
 * @return          ESP_OK: 成功
 */
esp_err_t uart_param_config(uart_port_t uart_num,
                             const uart_config_t *param);
```

### uart_config_t 结构体成员详解

```c
typedef struct {
    int baud_rate;           /* 波特率，如 115200 */
    uart_word_length_t data_bits;     /* 数据位长度 */
    uart_parity_t parity;             /* 校验位 */
    uart_stop_bits_t stop_bits;       /* 停止位 */
    uart_flow_ctrl_t flow_ctrl;       /* 流控方式 */
    uart_source_clk_t source_clk;     /* 时钟源 */
} uart_config_t;
```

各成员详细说明：

| 成员 | 类型 | 常用值 | 说明 |
|------|------|--------|------|
| `baud_rate` | int | 115200 | ==波特率== |
| `data_bits` | uart_word_length_t | `UART_DATA_8_BITS` | 数据位（5/6/7/8） |
| `parity` | uart_parity_t | `UART_PARITY_DISABLE` | 校验位（DISABLE/EVEN/ODD） |
| `stop_bits` | uart_stop_bits_t | `UART_STOP_BITS_1` | 停止位（1/1.5/2） |
| `flow_ctrl` | uart_flow_ctrl_t | `UART_HW_FLOWCTRL_DISABLE` | 流控（DISABLE/RTS/CTS/RTS_CTS） |
| `source_clk` | uart_source_clk_t | `UART_SCLK_APB` | 时钟源（APB/RTC/XTAL） |

### uart_set_pin()

```c
/**
 * @brief 设置UART的TX/RX引脚
 * @param uart_num  UART端口号
 * @param tx_pin    TX引脚编号，-1表示不设置
 * @param rx_pin    RX引脚编号，-1表示不设置
 * @param rts_pin   RTS引脚编号，-1表示不设置
 * @param cts_pin   CTS引脚编号，-1表示不设置
 * @return          ESP_OK: 成功
 */
esp_err_t uart_set_pin(uart_port_t uart_num,
                        int tx_pin, int rx_pin,
                        int rts_pin, int cts_pin);
```

### uart_write_bytes()

```c
/**
 * @brief 通过UART发送数据
 * @param uart_num  UART端口号
 * @param src       发送数据缓冲区指针
 * @param size      发送数据长度（字节）
 * @return          实际发送的字节数，-1表示错误
 */
int uart_write_bytes(uart_port_t uart_num, const void *src, size_t size);
```

### uart_read_bytes()

```c
/**
 * @brief 通过UART接收数据
 * @param uart_num  UART端口号
 * @param buf       接收缓冲区指针
 * @param length    期望读取的最大字节数
 * @param ticks_to_wait  等待超时（FreeRTOS ticks）
 * @return          实际读取的字节数
 */
int uart_read_bytes(uart_port_t uart_num, void *buf,
                     uint32_t length, TickType_t ticks_to_wait);
```

### uart_enable_rx_intr()

```c
/**
 * @brief 使能UART接收中断
 * @param uart_num  UART端口号
 * @param enable    是否使能（true/false）
 * @return          ESP_OK: 成功
 */
esp_err_t uart_enable_rx_intr(uart_port_t uart_num, bool enable);
```

## 代码示例：UART0与电脑串口助手通信

### 完整代码

```c
#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/uart.h"

/* UART配置 */
#define UART_NUM        UART_NUM_0       /* 使用UART0 */
#define BAUD_RATE       115200           /* 波特率 */
#define TX_PIN          GPIO_NUM_43      /* UART0默认TX引脚 */
#define RX_PIN          GPIO_NUM_44      /* UART0默认RX引脚 */
#define BUF_SIZE        1024             /* 缓冲区大小 */

/**
 * @brief 初始化UART
 */
void uart_init(void)
{
    /* UART配置参数 */
    const uart_config_t uart_cfg = {
        .baud_rate = BAUD_RATE,
        .data_bits = UART_DATA_8_BITS,          /* 8位数据位 */
        .parity = UART_PARITY_DISABLE,           /* 无校验 */
        .stop_bits = UART_STOP_BITS_1,           /* 1位停止位 */
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,   /* 无流控 */
        .source_clk = UART_SCLK_APB,             /* APB时钟 */
    };

    /* 安装UART驱动 */
    uart_driver_install(UART_NUM, BUF_SIZE * 2, BUF_SIZE, 0, NULL, 0);

    /* 配置UART参数 */
    uart_param_config(UART_NUM, &uart_cfg);

    /* 设置TX/RX引脚 */
    uart_set_pin(UART_NUM, TX_PIN, RX_PIN,
                 UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
}

/**
 * @brief UART发送字符串
 * @param str  要发送的字符串
 */
void uart_send_string(const char *str)
{
    uart_write_bytes(UART_NUM, str, strlen(str));
}

void app_main(void)
{
    uint8_t *data = (uint8_t *)malloc(BUF_SIZE + 1);

    printf("UART串口通信实验启动!\n");

    /* 初始化UART */
    uart_init();

    /* 发送欢迎信息 */
    uart_send_string("\r\n================================\r\n");
    uart_send_string("  ESP32-S3 UART Communication  \r\n");
    uart_send_string("================================\r\n");
    uart_send_string("Please input data (echo mode):\r\n");

    /* 主循环：接收数据并回显 */
    while (1)
    {
        /* 读取UART接收到的数据 */
        int len = uart_read_bytes(UART_NUM, data, BUF_SIZE,
                                   pdMS_TO_TICKS(100));

        if (len > 0)
        {
            data[len] = '\0'; /* 添加字符串结束符 */

            /* 回显接收到的数据 */
            printf("Received %d bytes: %s", len, data);

            /* 回显到串口助手 */
            uart_send_string("Echo: ");
            uart_write_bytes(UART_NUM, data, len);
        }
    }

    free(data);
}
```

### 使用事件队列的UART通信

```c
#include "driver/uart.h"
#include "freertos/queue.h"

#define UART_BUF_SIZE    (1024)
#define RD_BUF_SIZE      (1024)

static QueueHandle_t uart0_queue;

/**
 * @brief UART事件处理任务
 */
void uart_event_task(void *pvParameters)
{
    uart_event_t event;
    uint8_t *data = (uint8_t *)malloc(RD_BUF_SIZE + 1);

    while (1)
    {
        /* 等待UART事件 */
        if (xQueueReceive(uart0_queue, (void *)&event,
                          portMAX_DELAY))
        {
            /* 接收数据事件 */
            if (event.type == UART_DATA)
            {
                int len = uart_read_bytes(UART_NUM, data,
                                           event.size,
                                           portMAX_DELAY);

                if (len > 0)
                {
                    data[len] = '\0';
                    printf("UART Data: %s", data);
                }
            }
        }
    }

    free(data);
    vTaskDelete(NULL);
}

void app_main(void)
{
    /* UART配置 */
    uart_config_t uart_cfg = {
        .baud_rate = 115200,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_APB,
    };

    /* 安装UART驱动（带事件队列） */
    uart_driver_install(UART_NUM, UART_BUF_SIZE * 2,
                        UART_BUF_SIZE, 20,
                        &uart0_queue, 0);

    uart_param_config(UART_NUM, &uart_cfg);
    uart_set_pin(UART_NUM, TX_PIN, RX_PIN,
                 UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);

    /* 创建UART事件处理任务 */
    xTaskCreate(uart_event_task, "uart_event_task",
                2048, NULL, 12, NULL);
}
```

## 注意事项

> [!warning] UART0默认引脚和日志输出
> - UART0的==默认TX引脚为GPIO43，RX引脚为GPIO44==
> - UART0==默认用于系统日志输出==，`printf()` 的内容会通过UART0发送
> - 如果需要将UART0用于自定义通信，建议在 `menuconfig` 中将日志输出重定向到其他UART或关闭

> [!important] 波特率必须匹配
> ==通信双方的波特率必须一致==，否则接收到的数据会出现乱码。常用波特率为 115200 bps。

> [!tip] 引脚映射
> ESP32-S3支持通过GPIO矩阵将UART映射到任意GPIO引脚，但使用默认引脚可以获得最佳性能和兼容性。

> [!bug] 常见问题
> - **乱码**：检查波特率是否匹配、数据格式是否一致（8N1）
> - **收不到数据**：检查TX/RX是否接反（交叉连接：TX接RX，RX接TX）
> - **数据丢失**：增大接收缓冲区大小或使用中断/事件模式

## 相关链接

- [[12-EXIT外部中断]] - GPIO外部中断实验
- [[14-ESPTIMER实验]] - ESP Timer定时器实验

---

> [!quote] 参考资料
> 正点原子《ESP32-S3使用指南 -- IDF版 V1.6》第13章

---

上一篇：[[12-EXIT外部中断]] | 下一篇：[[14-ESPTIMER实验]]
