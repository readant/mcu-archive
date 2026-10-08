---
title: 第18章 硬件PWM（LEDC硬件渐变）
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - PWM
  - LEDC
  - 硬件渐变
  - Fade
aliases:
  - 硬件PWM
  - LEDC Fade
  - 硬件渐变
  - 18-硬件PWM
---

# 第18章 硬件PWM（LEDC硬件渐变）

## 概述

本章介绍ESP32-S3的LEDC==硬件渐变（Fade）==功能。与[[17-软件PWM]]中通过CPU软件控制占空比变化不同，LEDC硬件渐变功能可以==由硬件自动完成占空比的渐变过程==，无需CPU持续干预，大大降低了CPU占用率。

## LEDC硬件渐变功能

### 工作原理

LEDC硬件渐变功能的原理是：配置起始占空比和目标占空比后，==硬件会自动在指定的时间或步数内逐步改变占空比==，实现平滑的渐变效果。

```
软件PWM（CPU控制）：

CPU:  设置duty=100 → 延时 → 设置duty=200 → 延时 → 设置duty=300 → ...
      ↑                                              ↑
      └──────────── CPU持续干预 ──────────────────────┘

硬件渐变（硬件自动）：

CPU:  设置渐变参数（起始值→目标值，时间）→ 启动渐变 → CPU自由执行其他任务
      ↑                                              ↑
      └──── 只需一次配置 ────────────────────────────┘

硬件: 自动完成 100 → 200 → 300 → ... → 1000
```

### 与软件PWM的区别

| 特性 | 软件PWM（[[17-软件PWM]]） | 硬件PWM（本章） |
|------|-------------------------|----------------|
| 占空比变化方式 | CPU逐步设置 | ==硬件自动渐变== |
| CPU占用 | ==高==（需要持续干预） | ==极低==（配置后自动完成） |
| 渐变平滑度 | 取决于步进值和延时 | ==硬件保证平滑== |
| 灵活性 | 高（可任意控制） | 中（线性渐变） |
| 代码复杂度 | 较高 | ==较低== |
| 适用场景 | 复杂控制逻辑 | ==呼吸灯、平滑过渡== |

> [!tip] 什么时候使用硬件渐变？
> 当需要==平滑的线性渐变效果==且不需要复杂的控制逻辑时，优先使用硬件渐变功能。这样可以释放CPU资源用于处理其他任务。

## 渐变模式

LEDC硬件渐变支持两种配置方式：

### 1. 按时间渐变（Fade with Time）

指定渐变的总时间，硬件自动计算每步的变化量。

```c
ledc_set_fade_with_time(mode, channel, target_duty, fade_time_ms);
```

### 2. 按步数渐变（Fade with Step）

指定渐变的步数和每步的时间间隔。

```c
ledc_set_fade_with_step(mode, channel, target_duty, step_num, step_time_ms);
```

## 关键API函数

### ledc_fade_func_install()

```c
/**
 * @brief 安装LEDC渐变功能
 * @param intr_alloc_flags  中断分配标志
 * @return                  ESP_OK: 成功
 */
esp_err_t ledc_fade_func_install(int intr_alloc_flags);
```

> [!important] 使用前必须安装
> ==在使用渐变功能之前，必须先调用 `ledc_fade_func_install()` 安装渐变服务==。该函数会分配渐变所需的中断资源。通常在程序初始化时调用一次。

### ledc_fade_func_uninstall()

```c
/**
 * @brief 卸载LEDC渐变功能
 */
void ledc_fade_func_uninstall(void);
```

> [!warning] 卸载前停止所有渐变
> 在卸载渐变功能之前，应确保==所有通道的渐变操作已完成==，否则可能导致未定义行为。

### ledc_set_fade_with_time()

```c
/**
 * @brief 设置按时间渐变
 * @param speed_mode    LEDC模式
 * @param channel       通道编号
 * @param target_duty   目标占空比值
 * @param max_fade_time_ms  渐变总时间（毫秒）
 * @return              ESP_OK: 成功
 */
esp_err_t ledc_set_fade_with_time(ledc_mode_t speed_mode,
                                   ledc_channel_t channel,
                                   uint32_t target_duty,
                                   int max_fade_time_ms);
```

> [!note] 渐变起始值
> 渐变的==起始占空比为当前通道的占空比值==。因此在使用渐变之前，通常需要先设置初始占空比。

### ledc_set_fade_with_step()

```c
/**
 * @brief 设置按步数渐变
 * @param speed_mode    LEDC模式
 * @param channel       通道编号
 * @param target_duty   目标占空比值
 * @param scale         步数
 * @param cycle_num     每步的PWM周期数
 * @return              ESP_OK: 成功
 */
esp_err_t ledc_set_fade_with_step(ledc_mode_t speed_mode,
                                   ledc_channel_t channel,
                                   uint32_t target_duty,
                                   uint32_t scale,
                                   uint32_t cycle_num);
```

### ledc_fade_start()

```c
/**
 * @brief 启动渐变
 * @param speed_mode    LEDC模式
 * @param channel       通道编号
 * @param fade_mode     渐变模式（等待/不等待）
 * @return              ESP_OK: 成功
 */
esp_err_t ledc_fade_start(ledc_mode_t speed_mode,
                           ledc_channel_t channel,
                           ledc_fade_mode_t fade_mode);
```

### 渐变模式标志

| 标志 | 说明 |
|------|------|
| `LEDC_FADE_NO_WAIT` | ==不等待==渐变完成，立即返回 |
| `LEDC_FADE_WAIT_DONE` | ==等待==渐变完成后返回 |

> [!tip] 渐变模式选择
> - `LEDC_FADE_NO_WAIT`：适合==异步操作==，启动渐变后CPU可以执行其他任务
> - `LEDC_FADE_WAIT_DONE`：适合==同步操作==，等待渐变完成后再执行后续代码

## 代码示例：硬件渐变呼吸灯

### 完整代码

```c
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/ledc.h"

/* LED引脚定义 */
#define LED_GPIO        GPIO_NUM_0

/* LEDC配置 */
#define LEDC_MODE       LEDC_LOW_SPEED_MODE   /* 低速模式 */
#define LEDC_TIMER      LEDC_TIMER_0          /* 定时器0 */
#define LEDC_CHANNEL    LEDC_CHANNEL_0        /* 通道0 */
#define LEDC_DUTY_RES   LEDC_TIMER_10_BIT     /* 10位分辨率（0~1023） */
#define LEDC_FREQUENCY  5000                  /* 5kHz */

/* 呼吸灯参数 */
#define FADE_TIME_MS    1000                  /* 渐变时间（ms） */
#define BREATH_DELAY_MS 500                   /* 呼吸间隔（ms） */

/* 最大占空比值 */
#define MAX_DUTY        ((1 << LEDC_DUTY_RES) - 1) /* 1023 */

/**
 * @brief 初始化LEDC
 */
void ledc_init(void)
{
    /* 配置LEDC定时器 */
    ledc_timer_config_t ledc_timer = {
        .speed_mode = LEDC_MODE,
        .duty_resolution = LEDC_DUTY_RES,
        .timer_num = LEDC_TIMER,
        .freq_hz = LEDC_FREQUENCY,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ledc_timer_config(&ledc_timer);

    /* 配置LEDC通道 */
    ledc_channel_config_t ledc_channel = {
        .speed_mode = LEDC_MODE,
        .channel = LEDC_CHANNEL,
        .timer_sel = LEDC_TIMER,
        .gpio_num = LED_GPIO,
        .duty = 0,                          /* 初始占空比为0 */
        .intr_type = LEDC_INTR_DISABLE,
    };
    ledc_channel_config(&ledc_channel);

    /* 安装渐变功能 */
    ledc_fade_func_install(0);

    printf("LEDC Fade initialized (freq: %dHz, fade_time: %dms)\n",
           LEDC_FREQUENCY, FADE_TIME_MS);
}

/**
 * @brief 硬件渐变呼吸灯效果
 */
void breath_led_hardware(void)
{
    while (1)
    {
        /* 渐亮：从0渐变到最大占空比 */
        ledc_set_duty(LEDC_MODE, LEDC_CHANNEL, 0);
        ledc_update_duty(LEDC_MODE, LEDC_CHANNEL);

        ledc_set_fade_with_time(LEDC_MODE, LEDC_CHANNEL,
                                 MAX_DUTY, FADE_TIME_MS);
        ledc_fade_start(LEDC_MODE, LEDC_CHANNEL,
                         LEDC_FADE_WAIT_DONE);

        printf("Fade up complete\n");

        /* 保持最大亮度 */
        vTaskDelay(pdMS_TO_TICKS(BREATH_DELAY_MS));

        /* 渐暗：从最大占空比渐变到0 */
        ledc_set_fade_with_time(LEDC_MODE, LEDC_CHANNEL,
                                 0, FADE_TIME_MS);
        ledc_fade_start(LEDC_MODE, LEDC_CHANNEL,
                         LEDC_FADE_WAIT_DONE);

        printf("Fade down complete\n");

        /* 保持熄灭 */
        vTaskDelay(pdMS_TO_TICKS(BREATH_DELAY_MS));
    }
}

/**
 * @brief 异步渐变示例（不等待渐变完成）
 */
void async_fade_example(void)
{
    while (1)
    {
        /* 渐亮（不等待） */
        ledc_set_fade_with_time(LEDC_MODE, LEDC_CHANNEL,
                                 MAX_DUTY, FADE_TIME_MS);
        ledc_fade_start(LEDC_MODE, LEDC_CHANNEL,
                         LEDC_FADE_NO_WAIT);

        printf("Fade up started (async)\n");

        /* 在渐变过程中，CPU可以执行其他任务 */
        vTaskDelay(pdMS_TO_TICKS(FADE_TIME_MS + BREATH_DELAY_MS));

        /* 渐暗（不等待） */
        ledc_set_fade_with_time(LEDC_MODE, LEDC_CHANNEL,
                                 0, FADE_TIME_MS);
        ledc_fade_start(LEDC_MODE, LEDC_CHANNEL,
                         LEDC_FADE_NO_WAIT);

        printf("Fade down started (async)\n");

        vTaskDelay(pdMS_TO_TICKS(FADE_TIME_MS + BREATH_DELAY_MS));
    }
}

void app_main(void)
{
    printf("硬件PWM（LEDC硬件渐变）实验启动!\n");

    /* 初始化LEDC */
    ledc_init();

    /* 启动硬件渐变呼吸灯 */
    breath_led_hardware();
}
```

### 按步数渐变示例

```c
/**
 * @brief 按步数渐变示例
 */
void step_fade_example(void)
{
    /* 从0渐变到MAX_DUTY，分100步，每步10个PWM周期 */
    ledc_set_duty(LEDC_MODE, LEDC_CHANNEL, 0);
    ledc_update_duty(LEDC_MODE, LEDC_CHANNEL);

    ledc_set_fade_with_step(LEDC_MODE, LEDC_CHANNEL,
                             MAX_DUTY,     /* 目标占空比 */
                             100,          /* 步数 */
                             10);          /* 每步的PWM周期数 */
    ledc_fade_start(LEDC_MODE, LEDC_CHANNEL,
                     LEDC_FADE_WAIT_DONE);
}
```

## 软件PWM与硬件PWM的性能对比

### CPU占用率对比

```
软件PWM呼吸灯（10位分辨率，步进5，延时10ms）：
  CPU占用率：约 5~10%（取决于延时精度）

硬件渐变呼吸灯（10位分辨率，渐变时间1000ms）：
  CPU占用率：约 0.1%（仅启动时需要CPU干预）
```

### 功能对比总结

| 对比项 | 软件PWM | 硬件PWM（Fade） |
|--------|---------|----------------|
| CPU占用 | 较高 | ==极低== |
| 渐变类型 | 任意（可自定义曲线） | ==线性渐变== |
| 代码量 | 较多 | ==较少== |
| 实时性 | 受任务调度影响 | ==硬件保证== |
| 多通道同步 | 需要软件协调 | ==支持== |
| 复杂度 | 简单 | 简单 |
| 推荐场景 | 复杂控制 | ==呼吸灯、平滑过渡== |

> [!tip] 实际项目建议
> - 简单的LED呼吸灯效果 → ==硬件渐变==（代码简洁，CPU占用低）
> - 需要非线性渐变曲线（如指数曲线） → ==软件PWM==（灵活可控）
> - 多通道同步渐变 → ==硬件渐变==（硬件自动同步）
> - 需要根据外部输入动态调整 → ==软件PWM==（响应更灵活）

## 注意事项

> [!important] 使用前必须安装渐变功能
> ==`ledc_fade_func_install()` 必须在使用任何渐变API之前调用==，否则渐变功能不可用。

> [!warning] 渐变起始值
> 硬件渐变的起始值是==当前通道的实际占空比==。如果需要从特定值开始渐变，必须先设置初始占空比并调用 `ledc_update_duty()`。

> [!note] 渐变与手动设置占空比的冲突
> 在渐变过程中，如果手动调用 `ledc_set_duty()` 修改占空比，可能会导致==渐变被中断或产生异常行为==。建议在渐变完成后再修改占空比。

> [!bug] 常见问题
> - **渐变不生效**：检查是否调用了 `ledc_fade_func_install()`
> - **渐变不平滑**：检查频率和分辨率配置是否合理
> - **程序崩溃**：渐变功能未正确安装或卸载
> - **多通道渐变不同步**：确保所有通道使用相同的定时器配置

## 相关链接

- [[17-软件PWM]] - 软件PWM（LEDC软件控制）实验
- [[19-IIC-EXIO]] - IIC扩展IO实验

---

> [!quote] 参考资料
> 正点原子《ESP32-S3使用指南 -- IDF版 V1.6》第18章

---

上一篇：[[17-软件PWM]] | 下一篇：[[19-IIC-EXIO]]
