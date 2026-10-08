---
title: 第17章 软件PWM（LEDC软件控制）
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - PWM
  - LEDC
  - 软件
aliases:
  - 软件PWM
  - LEDC实验
  - 17-软件PWM
---

# 第17章 软件PWM（LEDC软件控制）

## 概述

本章介绍ESP32-S3的LEDC（LED PWM Controller）外设，通过软件方式控制PWM输出。LEDC是ESP32-S3内置的==PWM控制器==，主要用于LED亮度调节、电机速度控制等场景。本章讲解如何通过软件动态修改占空比来实现PWM控制。

## PWM原理

### 基本概念

PWM（Pulse Width Modulation，脉冲宽度调制）通过改变==占空比==来控制输出信号的平均电压。

```
PWM信号示意图：

高电平 ─┐    ┌────────┐    ┌────────
        │    │        │    │
低电平 ─┘────┘        └────┘
        ←─ T ─→
        ← Ton →← Toff→

占空比 = Ton / T × 100%

占空比 0%：  ──────────────── （全低）
占空比 25%： ┐    ┌──────────
             │    │
             └────┘
占空比 50%： ┐    ┌    ┌    ┌
             │    │    │    │
             └────┘────┘────┘
占空比 100%：──────────────── （全高）
```

### 关键参数

| 参数 | 说明 | 关系 |
|------|------|------|
| ==频率==（Frequency） | PWM信号的周期频率 | f = 1/T |
| ==占空比==（Duty Cycle） | 高电平时间占周期的比例 | Duty = Ton/T x 100% |
| ==分辨率==（Resolution） | 占空比的调节精度（位数） | 2^resolution 个级别 |

> [!tip] 频率与分辨率的关系
> 频率和分辨率==相互制约==。分辨率越高，可调节的级别越多，但最大频率越低。例如：
> - 分辨率1位：2个级别（0%, 100%），最高频率80MHz
> - 分辨率8位：256个级别，最高频率约312.5kHz
> - 分辨率20位：1048576个级别，最高频率约76Hz

## ESP32-S3的LEDC控制器

### 硬件资源

ESP32-S3的LEDC控制器包含：

| 资源 | 数量 | 说明 |
|------|------|------|
| ==LEDC定时器== | ==4个== | 产生PWM基准信号 |
| ==LEDC通道== | ==16个== | 输出PWM信号到GPIO |

### LEDC模式

LEDC支持两种工作模式：

| 模式 | 宏定义 | 说明 |
|------|--------|------|
| ==低速模式== | `LEDC_LOW_SPEED_MODE` | 适合一般PWM应用 |
| ==高速模式== | `LEDC_HIGH_SPEED_MODE` | 适合高频率PWM应用 |

> [!note] 模式选择
> 在ESP-IDF 5.x版本中，LEDC的==低速模式和高速模式已合并==，统一使用 `LEDC_LOW_SPEED_MODE`。高速模式主要用于向后兼容。

### 软件PWM vs 硬件PWM

| 特性 | 软件PWM（本章） | 硬件PWM（[[18-硬件PWM]]） |
|------|----------------|------------------------|
| 占空比控制 | CPU软件设置 | 硬件自动渐变 |
| 渐变效果 | 需要CPU持续干预 | ==硬件自动完成== |
| CPU占用 | 较高 | ==极低== |
| 灵活性 | 高 | 中 |
| 适用场景 | 简单开关控制 | 呼吸灯、平滑过渡 |

## 关键API函数

### ledc_timer_config()

```c
/**
 * @brief 配置LEDC定时器
 * @param timer_conf  定时器配置结构体
 * @return            ESP_OK: 成功
 */
esp_err_t ledc_timer_config(const ledc_timer_config_t *timer_conf);
```

`ledc_timer_config_t` 结构体定义：

```c
typedef struct {
    ledc_mode_t speed_mode;      /* LEDC模式 */
    ledc_timer_bit_t duty_resolution; /* 占空比分辨率（位数） */
    ledc_timer_t timer_num;      /* 定时器编号（LEDC_TIMER_0~3） */
    uint32_t freq_hz;            /* PWM频率（Hz） */
    ledc_clk_cfg_t clk_cfg;      /* 时钟源配置 */
} ledc_timer_config_t;
```

| 成员 | 说明 | 常用值 |
|------|------|--------|
| `speed_mode` | LEDC模式 | `LEDC_LOW_SPEED_MODE` |
| `duty_resolution` | ==分辨率== | `LEDC_TIMER_8_BIT`（256级）、`LEDC_TIMER_10_BIT`（1024级） |
| `timer_num` | 定时器编号 | `LEDC_TIMER_0` ~ `LEDC_TIMER_3` |
| `freq_hz` | ==PWM频率== | 1000（1kHz）、5000（5kHz） |
| `clk_cfg` | 时钟源 | `LEDC_AUTO_CLK`（自动选择） |

### ledc_channel_config()

```c
/**
 * @brief 配置LEDC通道
 * @param ledc_conf  通道配置结构体
 * @return           ESP_OK: 成功
 */
esp_err_t ledc_channel_config(const ledc_channel_config_t *ledc_conf);
```

`ledc_channel_config_t` 结构体定义：

```c
typedef struct {
    ledc_mode_t speed_mode;      /* LEDC模式 */
    ledc_channel_t channel;      /* 通道编号（LEDC_CHANNEL_0~15） */
    ledc_timer_t timer_sel;      /* 关联的定时器 */
    int gpio_num;                /* 输出引脚 */
    uint32_t duty;               /* 初始占空比值 */
    int intr_type;               /* 中断类型 */
} ledc_channel_config_t;
```

| 成员 | 说明 | 常用值 |
|------|------|--------|
| `speed_mode` | LEDC模式 | `LEDC_LOW_SPEED_MODE` |
| `channel` | ==通道编号== | `LEDC_CHANNEL_0` ~ `LEDC_CHANNEL_15` |
| `timer_sel` | 关联定时器 | `LEDC_TIMER_0` ~ `LEDC_TIMER_3` |
| `gpio_num` | ==输出引脚== | 如 `GPIO_NUM_0` |
| `duty` | 初始占空比 | 0 ~ 2^resolution - 1 |
| `intr_type` | 中断类型 | `LEDC_INTR_DISABLE` |

### ledc_set_duty()

```c
/**
 * @brief 设置LEDC通道的占空比
 * @param speed_mode  LEDC模式
 * @param channel     通道编号
 * @param duty        占空比值（0 ~ 2^resolution - 1）
 * @return            ESP_OK: 成功
 */
esp_err_t ledc_set_duty(ledc_mode_t speed_mode,
                         ledc_channel_t channel,
                         uint32_t duty);
```

> [!tip] 占空比值范围
> 占空比值的范围取决于分辨率设置：
> - 8位分辨率：0 ~ 255
> - 10位分辨率：0 ~ 1023
> - 12位分辨率：0 ~ 4095
> - 15位分辨率：0 ~ 32767
> - 20位分辨率：0 ~ 1048575

### ledc_update_duty()

```c
/**
 * @brief 更新LEDC通道的占空比（使新的占空比生效）
 * @param speed_mode  LEDC模式
 * @param channel     通道编号
 * @return            ESP_OK: 成功
 */
esp_err_t ledc_update_duty(ledc_mode_t speed_mode,
                            ledc_channel_t channel);
```

> [!important] 设置占空比的两步操作
> ==设置占空比需要两步==：
> 1. 调用 `ledc_set_duty()` 设置占空比值
> 2. 调用 `ledc_update_duty()` 使占空比生效
>
> 如果只调用 `ledc_set_duty()` 而不调用 `ledc_update_duty()`，占空比不会实际改变。

### ledc_set_freq()

```c
/**
 * @brief 设置LEDC定时器的频率
 * @param speed_mode  LEDC模式
 * @param timer_num   定时器编号
 * @param freq_hz     频率（Hz）
 * @return            实际设置的频率
 */
uint32_t ledc_set_freq(ledc_mode_t speed_mode,
                        ledc_timer_t timer_num,
                        uint32_t freq_hz);
```

> [!note] 实际频率可能不同
> 由于硬件限制，`ledc_set_freq()` 返回的==实际频率可能与请求的频率略有不同==。

### ledc_stop()

```c
/**
 * @brief 停止LEDC通道输出
 * @param speed_mode  LEDC模式
 * @param channel     通道编号
 * @param idle_level  停止后的空闲电平（0: 低 / 1: 高）
 * @return            ESP_OK: 成功
 */
esp_err_t ledc_stop(ledc_mode_t speed_mode,
                     ledc_channel_t channel,
                     uint32_t idle_level);
```

## 代码示例：呼吸灯效果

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
#define BREATH_STEP     5                     /* 每步变化的占空比值 */
#define BREATH_DELAY_MS 10                    /* 每步延时（ms） */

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
        .intr_type = LEDC_INTR_DISABLE,     /* 禁用中断 */
    };
    ledc_channel_config(&ledc_channel);

    printf("LEDC initialized (freq: %dHz, resolution: %d bits)\n",
           LEDC_FREQUENCY, LEDC_DUTY_RES);
}

/**
 * @brief 呼吸灯效果（软件控制）
 */
void breath_led(void)
{
    uint32_t duty = 0;
    int8_t direction = 1; /* 1: 渐亮, -1: 渐暗 */

    /* 最大占空比值 */
    const uint32_t max_duty = (1 << LEDC_DUTY_RES) - 1; /* 1023 */

    while (1)
    {
        /* 设置占空比 */
        ledc_set_duty(LEDC_MODE, LEDC_CHANNEL, duty);
        ledc_update_duty(LEDC_MODE, LEDC_CHANNEL);

        /* 更新占空比 */
        duty += direction * BREATH_STEP;

        /* 边界检测 */
        if (duty >= max_duty)
        {
            duty = max_duty;
            direction = -1; /* 开始渐暗 */
        }
        else if (duty <= 0)
        {
            duty = 0;
            direction = 1;  /* 开始渐亮 */
        }

        /* 延时 */
        vTaskDelay(pdMS_TO_TICKS(BREATH_DELAY_MS));
    }
}

void app_main(void)
{
    printf("软件PWM（LEDC）实验启动!\n");

    /* 初始化LEDC */
    ledc_init();

    /* 启动呼吸灯效果 */
    breath_led();
}
```

### 多通道PWM控制示例

```c
/**
 * @brief 配置多个LEDC通道
 */
void multi_channel_pwm_init(void)
{
    /* 配置定时器（多个通道共享一个定时器） */
    ledc_timer_config_t timer_conf = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .duty_resolution = LEDC_TIMER_8_BIT,
        .timer_num = LEDC_TIMER_0,
        .freq_hz = 1000,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ledc_timer_config(&timer_conf);

    /* 通道0 → GPIO0 */
    ledc_channel_config_t ch0_conf = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .channel = LEDC_CHANNEL_0,
        .timer_sel = LEDC_TIMER_0,
        .gpio_num = GPIO_NUM_0,
        .duty = 0,
        .intr_type = LEDC_INTR_DISABLE,
    };
    ledc_channel_config(&ch0_conf);

    /* 通道1 → GPIO1 */
    ledc_channel_config_t ch1_conf = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .channel = LEDC_CHANNEL_1,
        .timer_sel = LEDC_TIMER_0,
        .gpio_num = GPIO_NUM_1,
        .duty = 0,
        .intr_type = LEDC_INTR_DISABLE,
    };
    ledc_channel_config(&ch1_conf);
}
```

## 注意事项

> [!warning] 定时器与通道的关系
> - 多个通道可以==共享同一个定时器==
> - 共享定时器的通道具有==相同的频率和分辨率==
> - 如果需要不同的频率，必须使用不同的定时器

> [!tip] 分辨率选择建议
> - LED亮度控制：8~10位分辨率足够
> - 电机控制：8~12位分辨率
> - 需要高精度：12~15位分辨率
> - 注意：分辨率越高，最大频率越低

> [!important] 占空比设置两步操作
> ==`ledc_set_duty()` + `ledc_update_duty()` == 是一对组合操作，缺一不可。也可以使用 `ledc_set_duty_and_update()` 一步完成。

> [!bug] 常见问题
> - **LED不亮**：检查GPIO编号和占空比设置
> - **亮度变化不平滑**：减小步进值或增加延时
> - **频率不准确**：检查分辨率和频率的兼容性

## 相关链接

- [[16-看门狗实验]] - 看门狗实验
- [[18-硬件PWM]] - 硬件PWM（LEDC硬件渐变）实验

---

> [!quote] 参考资料
> 正点原子《ESP32-S3使用指南 -- IDF版 V1.6》第17章

---

上一篇：[[16-看门狗实验]] | 下一篇：[[18-硬件PWM]]
