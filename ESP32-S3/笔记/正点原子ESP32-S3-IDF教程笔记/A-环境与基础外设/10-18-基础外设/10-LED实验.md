---
title: 第10章 LED实验（GPIO输出）
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - GPIO
  - LED
  - 输出
aliases:
  - LED实验
  - GPIO输出
  - 10-LED
---

# 第10章 LED实验（GPIO输出）

## 概述

本章介绍ESP32-S3的GPIO输出功能，通过控制GPIO引脚的电平状态来实现LED的亮灭控制。这是ESP32-S3最基础的外设实验之一，也是学习后续章节的基础。

## GPIO概述

ESP32-S3共有==45个GPIO==（GPIO0 ~ GPIO21, GPIO26 ~ GPIO48），其中部分引脚具有特殊功能：

- **Strapping Pin（启动模式选择引脚）**：GPIO0、GPIO3、GPIO45、GPIO46等
- **仅输入引脚**：GPIO26 ~ GPIO32
- **Flash/SPI引脚**：GPIO26 ~ GPIO32在通过SPI连接外部Flash时不可用
- **ADC/DAC引脚**：部分GPIO支持模拟功能

> [!note] GPIO功能复用
> ESP32-S3的每个GPIO都可以通过IO MUX和GPIO矩阵配置为多种功能，包括GPIO、UART、I2C、SPI、PWM等。GPIO矩阵允许将几乎任何数字信号路由到任何可用的GPIO引脚。

## GPIO输出模式配置流程

GPIO配置为输出模式的步骤如下：

1. **重置GPIO**：调用 `gpio_reset_pin()` 清除之前的配置
2. **设置方向**：调用 `gpio_set_direction()` 设置为输出模式
3. **设置电平**：调用 `gpio_set_level()` 控制输出高/低电平

### 正点原子开发板LED连接

正点原子ESP32-S3开发板上，LED的连接方式如下：

| LED | 控制引脚 | 说明 |
|-----|---------|------|
| LED0 | GPIO0 | 低电平点亮，高电平熄灭 |

> [!tip] LED驱动方式
> 正点原子开发板采用==低电平驱动==LED的方式，即GPIO输出低电平时LED点亮，输出高电平时LED熄灭。这是因为开发板上LED的阳极接VCC，阴极通过限流电阻连接到GPIO。

## 关键API函数

### gpio_reset_pin()

```c
/**
 * @brief 重置GPIO引脚到默认状态
 * @param gpio_num  GPIO编号
 */
void gpio_reset_pin(gpio_num_t gpio_num);
```

> [!note] 为什么要重置GPIO？
> 在配置GPIO之前，建议先调用此函数清除之前的所有配置（包括方向、中断、pull-up/pull-down等），避免残留配置影响当前功能。

### gpio_set_direction()

```c
/**
 * @brief 设置GPIO方向
 * @param gpio_num  GPIO编号
 * @param mode      GPIO模式
 * @return          ESP_OK: 成功
 */
esp_err_t gpio_set_direction(gpio_num_t gpio_num, gpio_mode_t mode);
```

`gpio_mode_t` 常用值：

| 模式 | 说明 |
|------|------|
| `GPIO_MODE_DISABLE` | 禁用GPIO |
| `GPIO_MODE_INPUT` | 输入模式 |
| `GPIO_MODE_OUTPUT` | ==输出模式== |
| `GPIO_MODE_INPUT_OUTPUT` | 输入输出模式（开漏） |

### gpio_set_level()

```c
/**
 * @brief 设置GPIO输出电平
 * @param gpio_num  GPIO编号
 * @param level     电平值：0（低电平）/ 1（高电平）
 * @return          ESP_OK: 成功
 */
esp_err_t gpio_set_level(gpio_num_t gpio_num, uint32_t level);
```

### gpio_config()

```c
/**
 * @brief 通过结构体批量配置GPIO
 * @param cfg  GPIO配置结构体指针
 * @return     ESP_OK: 成功
 */
esp_err_t gpio_config(const gpio_config_t *cfg);
```

`gpio_config_t` 结构体定义：

```c
typedef struct {
    uint64_t pin_bit_mask;          // GPIO引脚位掩码，如 (1ULL << GPIO_NUM_0)
    gpio_mode_t mode;               // GPIO模式
    gpio_pullup_t pull_up_en;       // 是否使能上拉
    gpio_pulldown_t pull_down_en;   // 是否使能下拉
    gpio_int_type_t intr_type;      // 中断类型
} gpio_config_t;
```

> [!tip] gpio_config() 的优势
> 使用 `gpio_config()` 可以一次性配置多个GPIO的参数，适合需要同时初始化多个引脚的场景。

## 代码示例：LED闪烁实验

### 完整代码

```c
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"

/* LED引脚定义 */
#define LED_GPIO    GPIO_NUM_0

/**
 * @brief 初始化LED GPIO
 */
void led_init(void)
{
    /* 重置GPIO配置 */
    gpio_reset_pin(LED_GPIO);

    /* 设置GPIO为输出模式 */
    gpio_set_direction(LED_GPIO, GPIO_MODE_OUTPUT);

    /* 默认熄灭LED（高电平） */
    gpio_set_level(LED_GPIO, 1);
}

/**
 * @brief LED翻转
 */
void led_toggle(void)
{
    static uint8_t led_state = 1;
    led_state = !led_state;
    gpio_set_level(LED_GPIO, led_state);
}

void app_main(void)
{
    printf("LED实验启动!\n");

    /* 初始化LED */
    led_init();

    /* 主循环：LED闪烁 */
    while (1)
    {
        gpio_set_level(LED_GPIO, 0);    /* 点亮LED */
        printf("LED ON\n");
        vTaskDelay(pdMS_TO_TICKS(500)); /* 延时500ms */

        gpio_set_level(LED_GPIO, 1);    /* 熄灭LED */
        printf("LED OFF\n");
        vTaskDelay(pdMS_TO_TICKS(500)); /* 延时500ms */
    }
}
```

### 使用 gpio_config() 结构体方式初始化

```c
void led_init_struct(void)
{
    gpio_config_t io_conf = {
        .pin_bit_mask = (1ULL << LED_GPIO),  /* 选择GPIO0 */
        .mode = GPIO_MODE_OUTPUT,             /* 输出模式 */
        .pull_up_en = GPIO_PULLUP_DISABLE,    /* 禁用上拉 */
        .pull_down_en = GPIO_PULLDOWN_DISABLE,/* 禁用下拉 */
        .intr_type = GPIO_INTR_DISABLE,       /* 禁用中断 */
    };

    gpio_config(&io_conf);
}
```

## 注意事项

> [!warning] GPIO0是Strapping Pin
> ==GPIO0是ESP32-S3的启动模式选择引脚（Strapping Pin）==。在芯片上电/复位时，GPIO0的电平状态决定了芯片的启动模式：
> - GPIO0 ==低电平==：进入下载模式（Download Mode）
> - GPIO0 ==高电平==：正常启动（SPI Flash Boot）
>
> 因此在使用GPIO0控制LED时，需要确保上电时GPIO0为高电平，否则芯片将无法正常启动。正点原子开发板已通过硬件电路处理了这个问题。

> [!bug] 常见问题
> - 如果LED不亮，检查GPIO编号是否正确
> - 如果芯片无法启动，检查GPIO0上电时的电平状态
> - 确保在 `menuconfig` 中没有将GPIO0配置为其他功能（如USB等）

> [!important] GPIO驱动能力
> ESP32-S3的GPIO默认驱动能力为弱驱动（约5mA），如果需要驱动更大负载，需要通过 `gpio_set_drive_capability()` 设置驱动能力，或使用外部驱动电路。

## 相关链接

- [[03-ESP32-S3基础知识]] - ESP32-S3芯片基础知识
- [[11-KEY实验]] - GPIO输入实验

---

> [!quote] 参考资料
> 正点原子《ESP32-S3使用指南 -- IDF版 V1.6》第10章

---

上一篇：[[09-自由RTOS实验]] | 下一篇：[[11-KEY实验]]
