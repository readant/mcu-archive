---
title: 第11章 KEY实验（GPIO输入）
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - GPIO
  - 按键
  - 输入
aliases:
  - KEY实验
  - GPIO输入
  - 按键检测
  - 11-KEY
---

# 第11章 KEY实验（GPIO输入）

## 概述

本章介绍ESP32-S3的GPIO输入功能，通过检测按键的按下与释放来控制LED的亮灭。本章重点讲解GPIO输入模式配置、按键消抖原理以及上拉/下拉电阻的概念。

## GPIO输入模式配置

GPIO配置为输入模式的步骤如下：

1. **重置GPIO**：调用 `gpio_reset_pin()` 清除之前的配置
2. **设置方向**：调用 `gpio_set_direction()` 设置为输入模式
3. **配置上下拉**：调用 `gpio_set_pull_mode()` 设置上拉或下拉电阻
4. **读取电平**：调用 `gpio_get_level()` 获取当前引脚电平

## 按键消抖原理

> [!important] 为什么需要消抖？
> 机械按键在按下和释放的瞬间，由于金属弹片的弹性形变，会产生==抖动==（bounce），导致电平在短时间内多次跳变。如果不进行消抖处理，一次按键操作可能会被识别为多次按键事件。

### 软件延时消抖

==软件延时消抖==是最常用的消抖方法，原理如下：

1. 检测到按键状态变化（按下或释放）
2. 延时10~20ms（等待抖动结束）
3. 再次检测按键状态
4. 如果状态与之前一致，确认按键有效

```
按键波形示意图：

理想波形：  ─────┐          ┌─────
                │          │
                └──────────┘

实际波形：  ─────┐ ┌┐┌┐┌───┐ ┌┐┌───
                │ ││ ││   │ ││
                └─┘└─┘└───┘─┘└───
                ← 抖动 →     ← 抖动 →
                约 5~10ms    约 5~10ms
```

### 上拉/下拉电阻概念

| 类型 | 说明 | 默认电平 |
|------|------|---------|
| ==上拉电阻== | 电阻连接到VCC，将引脚拉高 | 高电平 |
| ==下拉电阻== | 电阻连接到GND，将引脚拉低 | 低电平 |

> [!tip] 为什么要使用上下拉电阻？
> 当GPIO配置为输入模式且没有外部信号驱动时，引脚处于==浮空状态==（floating），电平不确定。上下拉电阻可以给引脚一个确定的默认电平，避免误触发。

## 正点原子开发板按键

正点原子ESP32-S3开发板上有4个按键：

| 按键 | 控制引脚 | 有效电平 | 说明 |
|------|---------|---------|------|
| KEY0 | GPIO1 | 低电平 | 按下接地 |
| KEY1 | GPIO2 | 低电平 | 按下接地 |
| KEY2 | GPIO3 | 低电平 | 按下接地 |
| ==WK_UP== | GPIO4 | ==高电平== | 按下接VCC |

> [!warning] WK_UP按键的特殊性
> ==WK_UP按键是高电平有效==，与其他三个按键不同。KEY0/KEY1/KEY2按下时引脚接地（低电平），而WK_UP按下时引脚接VCC（高电平）。因此WK_UP需要配置为==下拉==模式，而其他按键需要配置为==上拉==模式。

## 关键API函数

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

输入模式常用值：

| 模式 | 说明 |
|------|------|
| `GPIO_MODE_INPUT` | ==纯输入模式== |
| `GPIO_MODE_INPUT_OUTPUT` | 输入输出模式（开漏） |

### gpio_get_level()

```c
/**
 * @brief 获取GPIO当前电平
 * @param gpio_num  GPIO编号
 * @return          0: 低电平 / 1: 高电平
 */
int gpio_get_level(gpio_num_t gpio_num);
```

### gpio_set_pull_mode()

```c
/**
 * @brief 设置GPIO的上下拉模式
 * @param gpio_num  GPIO编号
 * @param pull      上拉/下拉模式
 * @return          ESP_OK: 成功
 */
esp_err_t gpio_set_pull_mode(gpio_num_t gpio_num, gpio_pull_mode_t pull);
```

`gpio_pull_mode_t` 常用值：

| 模式 | 说明 |
|------|------|
| `GPIO_PULLUP_ONLY` | ==仅上拉== |
| `GPIO_PULLDOWN_ONLY` | ==仅下拉== |
| `GPIO_PULLUP_PULLDOWN` | 同时使能上拉和下拉 |
| `GPIO_FLOATING` | 浮空（不使能上下拉） |

### gpio_pulldown_dis() / gpio_pullup_dis()

```c
/**
 * @brief 禁用GPIO下拉
 */
void gpio_pulldown_dis(gpio_num_t gpio_num);

/**
 * @brief 禁用GPIO上拉
 */
void gpio_pullup_dis(gpio_num_t gpio_num);
```

> [!note] 旧版API
> `gpio_pulldown_dis()` 和 `gpio_pullup_dis()` 是旧版API，推荐使用 `gpio_set_pull_mode()` 进行统一配置。

## 代码示例：按键检测+LED控制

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
#define KEY2_GPIO    GPIO_NUM_3
#define WK_UP_GPIO   GPIO_NUM_4

/* 按键有效电平宏 */
#define KEY0_PRESSED    (gpio_get_level(KEY0_GPIO) == 0)
#define KEY1_PRESSED    (gpio_get_level(KEY1_GPIO) == 0)
#define KEY2_PRESSED    (gpio_get_level(KEY2_GPIO) == 0)
#define WK_UP_PRESSED   (gpio_get_level(WK_UP_GPIO) == 1)

/* 消抖延时（ms） */
#define KEY_DEBOUNCE_MS  20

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
 * @brief 初始化按键GPIO
 */
void key_init(void)
{
    /* KEY0: 上拉模式，低电平有效 */
    gpio_reset_pin(KEY0_GPIO);
    gpio_set_direction(KEY0_GPIO, GPIO_MODE_INPUT);
    gpio_set_pull_mode(KEY0_GPIO, GPIO_PULLUP_ONLY);

    /* KEY1: 上拉模式，低电平有效 */
    gpio_reset_pin(KEY1_GPIO);
    gpio_set_direction(KEY1_GPIO, GPIO_MODE_INPUT);
    gpio_set_pull_mode(KEY1_GPIO, GPIO_PULLUP_ONLY);

    /* KEY2: 上拉模式，低电平有效 */
    gpio_reset_pin(KEY2_GPIO);
    gpio_set_direction(KEY2_GPIO, GPIO_MODE_INPUT);
    gpio_set_pull_mode(KEY2_GPIO, GPIO_PULLUP_ONLY);

    /* WK_UP: 下拉模式，高电平有效 */
    gpio_reset_pin(WK_UP_GPIO);
    gpio_set_direction(WK_UP_GPIO, GPIO_MODE_INPUT);
    gpio_set_pull_mode(WK_UP_GPIO, GPIO_PULLDOWN_ONLY);
}

/**
 * @brief 按键扫描（带消抖）
 * @return 按键值：0-无按键，1-KEY0，2-KEY1，3-KEY2，4-WK_UP
 */
uint8_t key_scan(void)
{
    static uint8_t key_up = 1; /* 按键松开标志 */

    if (key_up)
    {
        /* 检测是否有按键按下 */
        if (KEY0_PRESSED || KEY1_PRESSED || KEY2_PRESSED || WK_UP_PRESSED)
        {
            vTaskDelay(pdMS_TO_TICKS(KEY_DEBOUNCE_MS)); /* 消抖延时 */

            /* 再次确认按键状态 */
            if (KEY0_PRESSED)      { key_up = 0; return 1; }
            else if (KEY1_PRESSED) { key_up = 0; return 2; }
            else if (KEY2_PRESSED) { key_up = 0; return 3; }
            else if (WK_UP_PRESSED){ key_up = 0; return 4; }
        }
    }
    else
    {
        /* 等待按键释放 */
        if (!KEY0_PRESSED && !KEY1_PRESSED && !KEY2_PRESSED && !WK_UP_PRESSED)
        {
            key_up = 1;
        }
    }

    return 0; /* 无按键按下 */
}

void app_main(void)
{
    uint8_t key_val;

    printf("KEY实验启动!\n");

    /* 初始化LED和按键 */
    led_init();
    key_init();

    /* 主循环：按键扫描 */
    while (1)
    {
        key_val = key_scan();

        switch (key_val)
        {
        case 1: /* KEY0按下 */
            printf("KEY0 Pressed!\n");
            gpio_set_level(LED_GPIO, 0); /* 点亮LED */
            break;

        case 2: /* KEY1按下 */
            printf("KEY1 Pressed!\n");
            gpio_set_level(LED_GPIO, 1); /* 熄灭LED */
            break;

        case 3: /* KEY2按下 */
            printf("KEY2 Pressed!\n");
            gpio_set_level(LED_GPIO, !gpio_get_level(LED_GPIO)); /* 翻转LED */
            break;

        case 4: /* WK_UP按下 */
            printf("WK_UP Pressed!\n");
            gpio_set_level(LED_GPIO, !gpio_get_level(LED_GPIO)); /* 翻转LED */
            break;

        default:
            break;
        }

        vTaskDelay(pdMS_TO_TICKS(10)); /* 扫描间隔 */
    }
}
```

## 注意事项

> [!warning] 按键有效电平
> - KEY0、KEY1、KEY2：==低电平有效==（按下时引脚接地）
> - WK_UP：==高电平有效==（按下时引脚接VCC）
>
> 配置上下拉电阻时务必注意区别，否则按键检测会失败。

> [!tip] 消抖时间选择
> 一般机械按键的抖动时间在5~20ms之间，消抖延时设为==10~20ms==即可。延时太短可能导致消抖不彻底，太长则影响按键响应速度。

> [!bug] 常见问题
> - 按键无反应：检查GPIO编号是否正确，上下拉模式是否配置正确
> - 按键触发多次：消抖时间不够，增大 `KEY_DEBOUNCE_MS`
> - WK_UP按键行为异常：确认WK_UP配置为下拉模式

## 相关链接

- [[10-LED实验]] - GPIO输出实验（LED控制）
- [[12-EXIT外部中断]] - GPIO外部中断实验

---

> [!quote] 参考资料
> 正点原子《ESP32-S3使用指南 -- IDF版 V1.6》第11章

---

上一篇：[[10-LED实验]] | 下一篇：[[12-EXIT外部中断]]
