---
title: 第14章 ESPTIMER实验
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - ESP Timer
  - 定时器
  - 软件
aliases:
  - ESPTIMER实验
  - ESP定时器
  - 14-ESPTIMER
---

# 第14章 ESPTIMER实验

## 概述

本章介绍ESP32-S3的ESP Timer（高精度定时器）。ESP Timer是一个==52位硬件定时器==，提供==1微秒（1us）==的时间分辨率，适用于需要精确时间控制的场景，如定时采样、超时检测、周期性任务等。

## ESP Timer概述

### 硬件特性

| 特性 | 说明 |
|------|------|
| ==定时器位数== | 52位 |
| ==分辨率== | 1微秒（1us） |
| ==最大计时范围== | 约 2^52 us ≈ 1428万年 |
| ==时钟源== | APB时钟（通常80MHz） |
| ==运行上下文== | FreeRTOS定时器任务 |

> [!note] 52位定时器
> 52位的定时器宽度意味着即使连续运行数百万年也不会溢出，在实际应用中几乎不需要考虑溢出问题。

### 定时器类型

ESP Timer支持两种定时模式：

| 模式 | 说明 | 适用场景 |
|------|------|---------|
| ==单次定时==（One-shot） | 定时器触发一次后自动停止 | 超时检测、单次延迟 |
| ==周期定时==（Periodic） | 定时器周期性触发 | 周期性采样、心跳检测 |

### 运行上下文

> [!important] ESP Timer运行在定时器任务中
> ==ESP Timer的回调函数运行在FreeRTOS的定时器守护任务（Timer Daemon Task）上下文中==，而不是在中断上下文中。这意味着：
> - 回调函数可以调用部分FreeRTOS API（如 `xSemaphoreGive()`）
> - 回调函数仍然不能调用阻塞API（如 `vTaskDelay()`）
> - 回调函数的优先级较高（默认为22），不应执行耗时操作

## 关键API函数

### esp_timer_create()

```c
/**
 * @brief 创建ESP Timer定时器
 * @param args      定时器创建参数结构体指针
 * @param out_handle  输出定时器句柄
 * @return          ESP_OK: 成功
 */
esp_err_t esp_timer_create(const esp_timer_create_args_t *args,
                            esp_timer_handle_t *out_handle);
```

`esp_timer_create_args_t` 结构体定义：

```c
typedef struct {
    esp_timer_cb_t callback;        /* 回调函数 */
    void *arg;                      /* 传递给回调函数的参数 */
    esp_timer_dispatch_t dispatch_method; /* 分发方式 */
    const char *name;               /* 定时器名称（用于调试） */
} esp_timer_create_args_t;
```

| 成员 | 说明 |
|------|------|
| `callback` | ==定时器回调函数==，定时器到期时调用 |
| `arg` | 传递给回调函数的用户参数 |
| `dispatch_method` | `ESP_TIMER_TASK`（任务上下文）或 `ESP_TIMER_ISR`（中断上下文） |
| `name` | 定时器名称，方便调试识别 |

回调函数原型：

```c
typedef void (*esp_timer_cb_t)(void *arg);
```

### esp_timer_start_once()

```c
/**
 * @brief 单次启动定时器
 * @param timer     定时器句柄
 * @param timeout_us  超时时间（微秒）
 * @return          ESP_OK: 成功
 */
esp_err_t esp_timer_start_once(esp_timer_handle_t timer,
                                uint64_t timeout_us);
```

### esp_timer_start_periodic()

```c
/**
 * @brief 周期启动定时器
 * @param timer     定时器句柄
 * @param period_us 周期时间（微秒）
 * @return          ESP_OK: 成功
 */
esp_err_t esp_timer_start_periodic(esp_timer_handle_t timer,
                                    uint64_t period_us);
```

### esp_timer_stop()

```c
/**
 * @brief 停止定时器
 * @param timer     定时器句柄
 * @return          ESP_OK: 成功
 */
esp_err_t esp_timer_stop(esp_timer_handle_t timer);
```

### esp_timer_delete()

```c
/**
 * @brief 删除定时器
 * @param timer     定时器句柄
 * @return          ESP_OK: 成功
 */
esp_err_t esp_timer_delete(esp_timer_handle_t timer);
```

> [!warning] 删除前先停止
> 在删除定时器之前，应先调用 `esp_timer_stop()` 停止定时器。如果定时器正在运行时删除，可能导致未定义行为。

### esp_timer_get_time()

```c
/**
 * @brief 获取ESP Timer当前时间（微秒）
 * @return          当前时间（微秒），从系统启动开始计算
 */
int64_t esp_timer_get_time(void);
```

> [!tip] 获取高精度时间
> `esp_timer_get_time()` 返回的是==系统启动以来的微秒数==，精度为1us。适合用于性能测量、精确延时等场景。

## 代码示例：周期定时器实现LED闪烁

### 完整代码

```c
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_timer.h"

/* LED引脚定义 */
#define LED_GPIO    GPIO_NUM_0

/* 定时器句柄 */
static esp_timer_handle_t led_timer = NULL;

/* LED状态 */
static volatile uint8_t led_state = 1;

/**
 * @brief LED定时器回调函数
 * @param arg  用户参数（未使用）
 */
void led_timer_callback(void *arg)
{
    led_state = !led_state;
    gpio_set_level(LED_GPIO, led_state);

    if (led_state)
    {
        printf("LED OFF (timer callback)\n");
    }
    else
    {
        printf("LED ON (timer callback)\n");
    }
}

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
 * @brief 创建并启动ESP Timer
 */
void timer_init(void)
{
    /* 定时器创建参数 */
    const esp_timer_create_args_t timer_args = {
        .callback = &led_timer_callback,
        .arg = NULL,
        .dispatch_method = ESP_TIMER_TASK,  /* 在任务上下文中执行 */
        .name = "led_timer"                 /* 定时器名称 */
    };

    /* 创建定时器 */
    esp_timer_create(&timer_args, &led_timer);

    /* 周期启动，500ms = 500000us */
    esp_timer_start_periodic(led_timer, 500000);

    printf("ESP Timer started (period: 500ms)\n");
}

void app_main(void)
{
    printf("ESPTIMER实验启动!\n");

    /* 初始化LED */
    led_init();

    /* 初始化并启动定时器 */
    timer_init();

    /* 主循环 */
    while (1)
    {
        /* 获取当前时间 */
        int64_t now = esp_timer_get_time();
        printf("System uptime: %lld us\n", now);

        vTaskDelay(pdMS_TO_TICKS(5000)); /* 每5秒打印一次 */
    }
}
```

### 单次定时器示例

```c
static esp_timer_handle_t oneshot_timer = NULL;

void oneshot_callback(void *arg)
{
    printf("One-shot timer triggered after 2 seconds!\n");
    gpio_set_level(LED_GPIO, 0); /* 点亮LED */
}

void oneshot_timer_example(void)
{
    const esp_timer_create_args_t timer_args = {
        .callback = &oneshot_callback,
        .arg = NULL,
        .dispatch_method = ESP_TIMER_TASK,
        .name = "oneshot_timer"
    };

    esp_timer_create(&timer_args, &oneshot_timer);

    /* 2秒后触发一次 */
    esp_timer_start_once(oneshot_timer, 2000000); /* 2s = 2000000us */
    printf("One-shot timer started (2 seconds)\n");
}
```

## 注意事项

> [!important] 回调函数限制
> ESP Timer回调函数运行在==高优先级定时器任务==中，有以下限制：
> - ==不能调用阻塞API==：`vTaskDelay()`、`xQueueReceive()`（带超时）等
> - ==不能执行耗时操作==：应尽快返回，否则会影响其他定时器
> - ==不能调用printf==（在ISR分发模式下）：printf是阻塞操作
> - 可以调用 `xSemaphoreGive()`、`xQueueSendFromISR()` 等非阻塞API

> [!warning] 定时器精度
> ESP Timer的理论精度为1us，但==实际精度受回调函数执行时间影响==。如果回调函数执行时间较长，会导致后续定时器触发时间偏移。建议回调函数执行时间远小于定时器周期。

> [!tip] dispatch_method选择
> - `ESP_TIMER_TASK`：回调在定时器任务中执行，==可以调用部分FreeRTOS API==
> - `ESP_TIMER_ISR`：回调在中断中执行，==只能调用FromISR后缀的API==
>
> 一般推荐使用 `ESP_TIMER_TASK`，除非对实时性有极高要求。

> [!bug] 常见问题
> - 定时器不触发：检查是否成功创建了定时器并启动
> - 定时时间不准确：回调函数执行时间过长，优化回调函数
> - 系统崩溃：回调函数中使用了阻塞API

## 相关链接

- [[12-EXIT外部中断]] - GPIO外部中断实验
- [[15-GPTIMER实验]] - GPTIMER通用定时器实验

---

> [!quote] 参考资料
> 正点原子《ESP32-S3使用指南 -- IDF版 V1.6》第14章

---

上一篇：[[13-UART串口通信]] | 下一篇：[[15-GPTIMER实验]]
