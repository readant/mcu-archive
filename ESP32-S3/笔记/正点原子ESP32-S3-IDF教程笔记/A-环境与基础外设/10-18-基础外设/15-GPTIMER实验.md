---
title: 第15章 GPTIMER通用定时器
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - GPTIMER
  - 通用定时器
  - 硬件
aliases:
  - GPTIMER实验
  - 通用定时器
  - 15-GPTIMER
---

# 第15章 GPTIMER通用定时器

## 概述

本章介绍ESP32-S3的GPTIMER（General Purpose Timer，通用定时器）。与[[14-ESPTIMER实验]]中的ESP Timer不同，GPTIMER是==硬件定时器==，具有更灵活的配置选项，支持报警（Alarm）中断、捕获（Capture）模式等功能，适合需要精确硬件定时的应用场景。

## GPTIMER概述

### 硬件资源

ESP32-S3内置==2组通用定时器==，每组包含==2个定时器==，共4个定时器：

| 定时器组 | 定时器 | 宏定义 |
|---------|--------|--------|
| Timer Group 0 | Timer 0 | `GPTIMER0_TG0` |
| Timer Group 0 | Timer 1 | `GPTIMER1_TG0` |
| Timer Group 1 | Timer 0 | `GPTIMER0_TG1` |
| Timer Group 1 | Timer 1 | `GPTIMER1_TG1` |

### 主要特性

| 特性 | 说明 |
|------|------|
| ==定时器位数== | 54位（可配置为16/32/54位） |
| ==时钟源== | APB时钟（通常80MHz） |
| ==工作模式== | 上升计数 / 下降计数 |
| ==报警功能== | 支持报警中断 |
| ==捕获功能== | 支持测量外部信号频率/脉宽 |
| ==运行上下文== | 中断上下文 |

## 定时器工作模式

### 单次模式（One-shot）

定时器从初始值开始计数，到达报警值后触发报警并自动停止。

```
计数值：  0 ──→ ──→ ──→ ──→ Alarm Value ──→ 停止
                                    │
                                    ↓
                              触发报警中断
```

### 周期模式（Periodic）

定时器从初始值开始计数，到达报警值后触发报警并自动重新开始计数。

```
计数值：  0 ──→ ──→ ──→ Alarm Value ──→ 0 ──→ ──→ Alarm Value ──→ ...
                              │                       │
                              ↓                       ↓
                         触发报警中断            触发报警中断
```

### 定时器分辨率配置（时钟分频）

通过==时钟分频==可以调整定时器的分辨率和最大计时范围：

```c
/* 示例：APB时钟80MHz，分频系数80 */
/* 分辨率 = 80MHz / 80 = 1MHz → 1us */
/* 最大计时 = 2^54 / 1MHz ≈ 18014年 */
```

> [!tip] 分频系数选择
> - 分频系数越大，分辨率越低，但最大计时范围越大
> - 分频系数越小，分辨率越高，但最大计时范围越小
- 常用分频系数：80（1us分辨率）、8000（100us分辨率）

### 捕获模式（Capture）

GPTIMER支持==捕获模式==，可以测量外部信号的频率和脉宽：

- **频率测量**：通过捕获两个上升沿之间的时间差
- **脉宽测量**：通过捕获上升沿和下降沿之间的时间差

> [!note] 捕获模式
> 捕获模式需要将外部信号连接到定时器的捕获引脚（通过GPIO矩阵配置），定时器在信号边沿到来时自动记录当前计数值。

## 关键API函数

### gptimer_new_timer()

```c
/**
 * @brief 创建GPTIMER定时器
 * @param config    定时器配置结构体指针
 * @param ret_timer 输出定时器句柄
 * @return          ESP_OK: 成功
 */
esp_err_t gptimer_new_timer(const gptimer_config_t *config,
                             gptimer_handle_t *ret_timer);
```

`gptimer_config_t` 结构体定义：

```c
typedef struct {
    gptimer_clk_src_t clk_src;     /* 时钟源 */
    gptimer_direction_t direction;  /* 计数方向 */
    gptimer_resolution_t resolution_hz; /* 分辨率（Hz） */
    int intr_priority;              /* 中断优先级 */
    intr_shared_flags_t intr_shared; /* 中断共享标志 */
    gptimer_group_t group;          /* 定时器组 */
} gptimer_config_t;
```

| 成员 | 说明 | 常用值 |
|------|------|--------|
| `clk_src` | 时钟源 | `GPTIMER_CLK_SRC_DEFAULT`（APB时钟） |
| `direction` | 计数方向 | `GPTIMER_COUNT_UP`（上升）/ `GPTIMER_COUNT_DOWN`（下降） |
| `resolution_hz` | ==分辨率== | `1000000`（1us分辨率） |
| `intr_priority` | 中断优先级 | 1~7 |
| `group` | 定时器组 | `GPTIMER_GROUP_0` / `GPTIMER_GROUP_1` |

### gptimer_set_timer_direction()

```c
/**
 * @brief 设置定时器计数方向
 * @param timer     定时器句柄
 * @param direction 计数方向
 * @return          ESP_OK: 成功
 */
esp_err_t gptimer_set_timer_direction(gptimer_handle_t timer,
                                       gptimer_direction_t direction);
```

### gptimer_set_alarm_value()

```c
/**
 * @brief 设置报警值
 * @param timer     定时器句柄
 * @param alarm_value  报警值
 * @return          ESP_OK: 成功
 */
esp_err_t gptimer_set_alarm_value(gptimer_handle_t timer,
                                   uint64_t alarm_value);
```

### gptimer_set_alarm_action()

```c
/**
 * @brief 设置报警动作（回调函数）
 * @param timer     定时器句柄
 * @param config    报警配置结构体指针
 * @return          ESP_OK: 成功
 */
esp_err_t gptimer_set_alarm_action(gptimer_handle_t timer,
                                    const gptimer_alarm_config_t *config);
```

`gptimer_alarm_config_t` 结构体定义：

```c
typedef struct {
    uint64_t alarm_value;               /* 报警值 */
    uint64_t reload_count;              /* 重载值（自动重载模式） */
    gptimer_alarm_action_t alarm_action; /* 报警动作 */
    size_t auto_reload_on_alarm;        /* 是否自动重载 */
} gptimer_alarm_config_t;
```

| 报警动作 | 宏定义 | 说明 |
|---------|--------|------|
| 触发中断 | `GPTIMER_ALARM_ACTION_RELOAD` | 触发报警后自动重载 |
| 停止定时器 | `GPTIMER_ALARM_ACTION_STOP` | 触发报警后停止 |

### gptimer_enable() / gptimer_disable()

```c
/**
 * @brief 使能GPTIMER
 */
esp_err_t gptimer_enable(gptimer_handle_t timer);

/**
 * @brief 禁用GPTIMER
 */
esp_err_t gptimer_disable(gptimer_handle_t timer);
```

### gptimer_start() / gptimer_stop()

```c
/**
 * @brief 启动GPTIMER
 */
esp_err_t gptimer_start(gptimer_handle_t timer);

/**
 * @brief 停止GPTIMER
 */
esp_err_t gptimer_stop(gptimer_handle_t timer);
```

### gptimer_get_counter_value()

```c
/**
 * @brief 获取当前计数值
 * @param timer     定时器句柄
 * @param value     输出计数值
 * @return          ESP_OK: 成功
 */
esp_err_t gptimer_get_counter_value(gptimer_handle_t timer,
                                     uint64_t *value);
```

## 代码示例：GPTIMER周期中断实现LED闪烁

### 完整代码

```c
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "driver/gptimer.h"

/* LED引脚定义 */
#define LED_GPIO    GPIO_NUM_0

/* 定时器句柄 */
static gptimer_handle_t gptimer = NULL;

/* LED状态 */
static volatile uint8_t led_state = 1;

/**
 * @brief GPTIMER报警回调函数
 * @param timer     定时器句柄
 * @param edata     事件数据
 * @param user_ctx  用户上下文
 * @return          是否需要高优先级任务唤醒
 */
static bool IRAM_ATTR gptimer_alarm_cb(gptimer_handle_t timer,
                                        const gptimer_alarm_event_data_t *edata,
                                        void *user_ctx)
{
    /* 翻转LED */
    led_state = !led_state;
    gpio_set_level(LED_GPIO, led_state);

    return false; /* 不需要高优先级任务唤醒 */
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
 * @brief 初始化GPTIMER
 */
void gptimer_init(void)
{
    /* 定时器配置 */
    gptimer_config_t timer_config = {
        .clk_src = GPTIMER_CLK_SRC_DEFAULT,
        .direction = GPTIMER_COUNT_UP,
        .resolution_hz = 1000000, /* 1MHz → 1us分辨率 */
        .intr_priority = 1,       /* 最高中断优先级 */
    };

    /* 创建定时器 */
    gptimer_new_timer(&timer_config, &gptimer);

    /* 报警配置 */
    gptimer_alarm_config_t alarm_config = {
        .alarm_value = 500000,    /* 500000us = 500ms */
        .reload_count = 0,        /* 重载到0 */
        .alarm_action = GPTIMER_ALARM_ACTION_RELOAD, /* 自动重载 */
        .auto_reload_on_alarm = true, /* 周期模式 */
    };

    /* 设置报警动作 */
    gptimer_set_alarm_action(gptimer, &alarm_config);

    /* 注册报警回调 */
    gptimer_register_event_callbacks(gptimer,
        &(gptimer_event_callbacks_t){
            .on_alarm = gptimer_alarm_cb,
        }, NULL);

    /* 使能并启动定时器 */
    gptimer_enable(gptimer);
    gptimer_start(gptimer);

    printf("GPTIMER started (period: 500ms)\n");
}

void app_main(void)
{
    printf("GPTIMER实验启动!\n");

    /* 初始化LED */
    led_init();

    /* 初始化GPTIMER */
    gptimer_init();

    /* 主循环 */
    while (1)
    {
        uint64_t count_val;
        gptimer_get_counter_value(gptimer, &count_val);
        printf("Counter value: %llu\n", count_val);

        vTaskDelay(pdMS_TO_TICKS(2000));
    }
}
```

## GPTIMER与ESPTIMER的对比

| 特性 | GPTIMER | ESP Timer |
|------|---------|-----------|
| 类型 | ==硬件定时器== | 软件定时器（基于硬件） |
| 定时器数量 | 4个（2组 x 2个） | 理论上无限制 |
| 分辨率 | 可配置（通过分频） | 固定1us |
| 回调上下文 | ==中断上下文== | ==定时器任务上下文== |
| 捕获功能 | ==支持== | 不支持 |
| 精度 | 更高 | 较高 |
| API复杂度 | 较复杂 | 较简单 |
| 适用场景 | 精确定时、信号测量 | 通用定时、超时管理 |

> [!tip] 如何选择？
> - 需要==精确硬件定时==或==捕获外部信号== → 使用GPTIMER
> - 需要==简单定时==或==超时管理== → 使用ESP Timer
> - 回调中需要调用FreeRTOS API → 使用ESP Timer
> - 对实时性要求极高 → 使用GPTIMER

## 注意事项

> [!warning] 回调函数在中断上下文中执行
> GPTIMER的报警回调函数运行在==中断上下文==中，必须遵循ISR编写规则：
> - 不能调用阻塞API
> - 不能调用printf
> - 使用 `IRAM_ATTR` 修饰回调函数
> - 使用 `FromISR` 后缀的FreeRTOS API

> [!important] 使能与启动的区别
> - `gptimer_enable()`：使能定时器硬件，配置生效
> - `gptimer_start()`：启动计数
> - 必须先 `enable()` 再 `start()`
> - `stop()` 后可以再次 `start()`，无需重新 `enable()`

> [!bug] 常见问题
> - 定时器不触发：检查是否调用了 `enable()` 和 `start()`
> - 系统崩溃：回调函数中使用了阻塞API或未使用 `IRAM_ATTR`
> - 定时时间不准确：检查分辨率配置和报警值计算

## 相关链接

- [[14-ESPTIMER实验]] - ESP Timer定时器实验
- [[16-看门狗实验]] - 看门狗实验

---

> [!quote] 参考资料
> 正点原子《ESP32-S3使用指南 -- IDF版 V1.6》第15章

---

上一篇：[[14-ESPTIMER实验]] | 下一篇：[[16-看门狗实验]]
