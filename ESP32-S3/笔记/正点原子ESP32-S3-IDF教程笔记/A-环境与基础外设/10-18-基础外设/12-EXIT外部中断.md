---
title: 第12章 EXIT外部中断
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - GPIO
  - 中断
  - EXIT
aliases:
  - 外部中断
  - EXIT实验
  - GPIO中断
  - 12-EXIT
---

# 第12章 EXIT外部中断

## 概述

本章介绍ESP32-S3的GPIO外部中断功能。与[[11-KEY实验]]中的轮询方式不同，外部中断方式可以在按键按下时立即触发中断服务函数（ISR），无需在主循环中不断扫描按键状态，大大提高了系统的实时响应能力。

## 中断概念

### 什么是中断？

==中断（Interrupt）==是指CPU在执行程序的过程中，当出现某些突发事件（如外部信号变化、定时器溢出等）时，CPU暂停当前程序，转去处理该事件，处理完毕后再返回原来被中断的位置继续执行。

```
中断处理流程：

正常执行流：  ──→ 任务A ──→ 任务A ──→ 任务A ──→ 任务A ──→
                                          │
中断发生：                                ↓
中断处理：                                ──→ ISR ──→
                                                     │
返回：                                              ↓
继续执行：                                   ──→ 任务A ──→ 任务A ──→
```

### 中断优先级

ESP32-S3支持多级中断优先级（Level 1 ~ Level 7），==数字越小优先级越高==。高优先级中断可以打断低优先级中断的执行。

> [!note] ESP32-S3中断优先级
> - Level 1：最高优先级
> - Level 7：最低优先级
> - 默认情况下，GPIO中断使用Level 1优先级

## GPIO中断类型

ESP32-S3支持以下==5种中断触发类型==：

| 中断类型 | 宏定义 | 说明 |
|---------|--------|------|
| 低电平触发 | `GPIO_INTR_LOW_LEVEL` | 引脚保持低电平时持续触发 |
| 高电平触发 | `GPIO_INTR_HIGH_LEVEL` | 引脚保持高电平时持续触发 |
| ==下降沿触发== | `GPIO_INTR_NEGEDGE` | 电平从高变低的瞬间触发 |
| ==上升沿触发== | `GPIO_INTR_POSEDGE` | 电平从低变高的瞬间触发 |
| ==双边沿触发== | `GPIO_INTR_ANYEDGE` | 上升沿和下降沿都触发 |

> [!warning] 电平触发 vs 边沿触发
> - ==电平触发==（低/高电平）：只要电平满足条件就会持续触发中断，适合电平传感器
> - ==边沿触发==（上升/下降/双边沿）：仅在电平变化的瞬间触发一次，适合按键检测
>
> 按键检测推荐使用==下降沿触发==或==双边沿触发==。

## ESP32-S3的GPIO中断机制

ESP32-S3的GPIO中断处理流程：

1. **配置GPIO中断类型**：通过 `gpio_set_intr_type()` 设置触发方式
2. **安装ISR服务**：通过 `gpio_install_isr_service()` 初始化GPIO中断服务
3. **注册中断处理函数**：通过 `gpio_isr_handler_add()` 为指定GPIO注册ISR
4. **使能中断**：通过 `gpio_intr_enable()` 使能GPIO中断

> [!note] ISR服务机制
> ESP32-S3使用统一的GPIO ISR服务。所有GPIO中断共享一个中断入口，ISR服务内部根据触发中断的GPIO编号分发到对应的处理函数。

## ISR编写规则

> [!important] ISR编写注意事项
> 中断服务函数（ISR）运行在中断上下文中，必须遵循以下规则：
>
> 1. ==不能有阻塞操作==：不能调用 `vTaskDelay()`、`xQueueReceive()`（带超时）等阻塞API
> 2. ==不能调用printf==：printf是阻塞操作，且在中断中使用不安全
> 3. ==尽量短小精悍==：ISR应尽快完成，耗时操作应交给任务处理
> 4. ==不能使用浮点运算==：中断上下文中浮点运算需要特殊处理
> 5. ==使用FromISR后缀的API==：如 `xQueueSendFromISR()`、`xSemaphoreGiveFromISR()`

## 关键API函数

### gpio_set_intr_type()

```c
/**
 * @brief 设置GPIO中断触发类型
 * @param gpio_num  GPIO编号
 * @param intr_type 中断触发类型
 * @return          ESP_OK: 成功
 */
esp_err_t gpio_set_intr_type(gpio_num_t gpio_num, gpio_int_type_t intr_type);
```

### gpio_install_isr_service()

```c
/**
 * @brief 安装GPIO ISR服务（全局只需调用一次）
 * @param flags     ISR服务标志位，通常为0
 * @return          ESP_OK: 成功
 */
esp_err_t gpio_install_isr_service(int flags);
```

> [!tip] 只需调用一次
> `gpio_install_isr_service()` 在整个程序中==只需调用一次==。重复调用会返回 `ESP_ERR_INVALID_STATE` 错误。通常在 `app_main()` 的初始化阶段调用。

### gpio_isr_handler_add()

```c
/**
 * @brief 为指定GPIO添加中断处理函数
 * @param gpio_num  GPIO编号
 * @param isr_handler 中断处理函数指针
 * @param args      传递给处理函数的参数
 * @return          ESP_OK: 成功
 */
esp_err_t gpio_isr_handler_add(gpio_num_t gpio_num,
                                gpio_isr_t isr_handler,
                                void *args);
```

中断处理函数原型：

```c
typedef void (*gpio_isr_t)(void *arg);
```

### gpio_intr_enable() / gpio_intr_disable()

```c
/**
 * @brief 使能GPIO中断
 */
void gpio_intr_enable(gpio_num_t gpio_num);

/**
 * @brief 禁用GPIO中断
 */
void gpio_intr_disable(gpio_num_t gpio_num);
```

## 代码示例：按键外部中断控制LED

### 完整代码

```c
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"

/* LED引脚定义 */
#define LED_GPIO     GPIO_NUM_0

/* 按键引脚定义 */
#define KEY0_GPIO    GPIO_NUM_1
#define KEY1_GPIO    GPIO_NUM_2

/* LED状态标志（在中断中修改，在任务中读取） */
volatile uint8_t led_flag = 0;

/**
 * @brief 初始化LED
 */
void led_init(void)
{
    gpio_reset_pin(LED_GPIO);
    gpio_set_direction(LED_GPIO, GPIO_MODE_OUTPUT);
    gpio_set_level(LED_GPIO, 1); /* 默认熄灭 */
}

/**
 * @brief KEY0中断处理函数
 * @param arg  参数（未使用）
 */
void key0_isr_handler(void *arg)
{
    /* 延时消抖（注意：这里使用esp_rom_delay_us，非阻塞） */
    esp_rom_delay_us(20000); /* 20ms消抖 */

    /* 再次检测按键状态，确认有效 */
    if (gpio_get_level(KEY0_GPIO) == 0)
    {
        led_flag = 1; /* 设置标志，在主任务中处理 */
    }
}

/**
 * @brief KEY1中断处理函数
 * @param arg  参数（未使用）
 */
void key1_isr_handler(void *arg)
{
    /* 延时消抖 */
    esp_rom_delay_us(20000); /* 20ms消抖 */

    /* 再次检测按键状态，确认有效 */
    if (gpio_get_level(KEY1_GPIO) == 0)
    {
        led_flag = 2; /* 设置标志，在主任务中处理 */
    }
}

/**
 * @brief 初始化按键中断
 */
void key_exit_init(void)
{
    /* 配置KEY0 GPIO */
    gpio_config_t key0_conf = {
        .pin_bit_mask = (1ULL << KEY0_GPIO),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,     /* 使能上拉 */
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_NEGEDGE,        /* 下降沿触发 */
    };
    gpio_config(&key0_conf);

    /* 配置KEY1 GPIO */
    gpio_config_t key1_conf = {
        .pin_bit_mask = (1ULL << KEY1_GPIO),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_NEGEDGE,        /* 下降沿触发 */
    };
    gpio_config(&key1_conf);

    /* 安装GPIO ISR服务 */
    gpio_install_isr_service(0);

    /* 注册中断处理函数 */
    gpio_isr_handler_add(KEY0_GPIO, key0_isr_handler, NULL);
    gpio_isr_handler_add(KEY1_GPIO, key1_isr_handler, NULL);
}

void app_main(void)
{
    printf("EXIT外部中断实验启动!\n");

    /* 初始化LED */
    led_init();

    /* 初始化按键中断 */
    key_exit_init();

    /* 主循环：根据中断标志控制LED */
    while (1)
    {
        if (led_flag == 1)
        {
            printf("KEY0 Interrupt: LED ON\n");
            gpio_set_level(LED_GPIO, 0); /* 点亮LED */
            led_flag = 0;
        }
        else if (led_flag == 2)
        {
            printf("KEY1 Interrupt: LED OFF\n");
            gpio_set_level(LED_GPIO, 1); /* 熄灭LED */
            led_flag = 0;
        }

        vTaskDelay(pdMS_TO_TICKS(10));
    }
}
```

### 使用队列传递中断事件（推荐方式）

```c
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"

static QueueHandle_t gpio_evt_queue = NULL;

/* 中断处理函数：发送事件到队列 */
void key_isr_handler(void *arg)
{
    uint32_t gpio_num = (uint32_t)arg;
    xQueueSendFromISR(gpio_evt_queue, &gpio_num, NULL);
}

/* 中断处理任务 */
void gpio_task(void *arg)
{
    uint32_t io_num;
    while (1)
    {
        if (xQueueReceive(gpio_evt_queue, &io_num, portMAX_DELAY))
        {
            printf("GPIO[%ld] interrupt triggered\n", io_num);

            /* 根据GPIO编号处理事件 */
            if (io_num == KEY0_GPIO)
            {
                gpio_set_level(LED_GPIO, 0); /* 点亮LED */
            }
            else if (io_num == KEY1_GPIO)
            {
                gpio_set_level(LED_GPIO, 1); /* 熄灭LED */
            }
        }
    }
}

void app_main(void)
{
    /* 创建事件队列 */
    gpio_evt_queue = xQueueCreate(10, sizeof(uint32_t));

    /* 创建中断处理任务 */
    xTaskCreate(gpio_task, "gpio_task", 2048, NULL, 10, NULL);

    /* 注册中断处理函数（传递GPIO编号作为参数） */
    gpio_isr_handler_add(KEY0_GPIO, key_isr_handler, (void *)KEY0_GPIO);
    gpio_isr_handler_add(KEY1_GPIO, key_isr_handler, (void *)KEY1_GPIO);
}
```

> [!tip] 推荐使用队列方式
> 在实际项目中，推荐使用==FreeRTOS队列==在中断和任务之间传递数据。ISR只负责发送事件到队列，具体的处理逻辑放在任务中完成，这样可以保证ISR的执行时间尽可能短。

## 注意事项

> [!warning] ISR中不能使用阻塞API
> ==以下API不能在ISR中使用==：
> - `vTaskDelay()` - 阻塞延时
> - `xQueueReceive()` / `xSemaphoreTake()` - 带超时的阻塞版本
> - `printf()` - 可能导致阻塞
> - `malloc()` / `free()` - 非线程安全
>
> 应使用对应的 `FromISR` 后缀版本，如 `xQueueSendFromISR()`。

> [!bug] 中断抖动问题
> 机械按键的抖动可能导致一次按键触发多次中断。解决方案：
> 1. 在ISR中添加消抖延时（使用 `esp_rom_delay_us()`）
> 2. 在中断处理任务中添加软件消抖逻辑
> 3. 使用硬件RC滤波电路

> [!important] gpio_install_isr_service() 只能调用一次
> 如果多个模块都需要使用GPIO中断，`gpio_install_isr_service()` 只需在程序初始化时调用一次。后续直接使用 `gpio_isr_handler_add()` 添加处理函数即可。

## 相关链接

- [[11-KEY实验]] - GPIO输入实验（轮询方式检测按键）
- [[14-ESPTIMER实验]] - ESP Timer定时器实验

---

> [!quote] 参考资料
> 正点原子《ESP32-S3使用指南 -- IDF版 V1.6》第12章

---

上一篇：[[11-KEY实验]] | 下一篇：[[13-UART串口通信]]
