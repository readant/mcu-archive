---
title: 第34章 RGB触摸屏
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - 触摸屏
  - FT5x06
  - XPT2046
aliases:
  - RGB触摸屏
  - 触摸检测
  - Touch Screen
---

# 第34章 RGB触摸屏

## 概述

在 [[33-RGB显示屏]] 的基础上，本章介绍如何在RGB LCD上叠加==触摸屏功能==。通过触摸IC检测用户的触摸操作，获取触摸坐标，实现人机交互。

## 核心知识点

### 1. 触摸屏类型

| 类型 | 原理 | 优点 | 缺点 |
|------|------|------|------|
| ==电阻屏== | 压力感应 | 成本低、支持任意物体触摸 | 精度低、易磨损、不支持多点 |
| ==电容屏== | 电容感应 | 精度高、支持多点触控、耐用 | 成本高、需导电物体触摸 |

> [!tip] 选择建议
> 新项目推荐使用==电容触摸屏==（FT5x06等IC），体验更好。电阻屏（XPT2046等IC）适用于低成本场景。

### 2. 触摸IC介绍

#### FT5x06系列（电容触摸IC）

| 特性 | 参数 |
|------|------|
| 接口 | ==I2C== |
| 最大触点数 | 5点 |
| I2C地址 | 0x38 |
| 分辨率 | 取决于LCD分辨率 |
| 支持手势 | 点击、滑动、缩放等 |

#### XPT2046（电阻触摸IC）

| 特性 | 参数 |
|------|------|
| 接口 | ==SPI== |
| 触点数 | 单点 |
| 分辨率 | 12位（4096） |
| 参考电压 | 2.5V |

### 3. 触摸坐标校准

由于触摸屏的物理安装可能存在偏移和旋转，需要进行==坐标校准==。校准过程：

```
1. 显示四个角或五个校准点
2. 用户依次触摸各校准点
3. 记录触摸坐标与显示坐标的对应关系
4. 计算校准矩阵（仿射变换）
5. 后续触摸数据通过校准矩阵转换为显示坐标
```

> [!important] 校准必要性
| ==每次更换触摸屏或重新安装后都需要重新校准==。校准数据可以保存到NVS或文件系统中，避免每次开机都需要校准。

### 4. 触摸数据处理流程

```
触摸事件 → 读取触摸IC → 获取原始坐标 → 坐标校准 → 应用处理
```

## 关键API函数

### esp_lcd_touch_new_i2c_ft5x06()

创建FT5x06触摸IC驱动。

```c
esp_err_t esp_lcd_touch_new_i2c_ft5x06(const esp_lcd_panel_io_handle_t io,
                                         const esp_lcd_touch_config_t *config,
                                         esp_lcd_touch_handle_t *out_touch);
```

**esp_lcd_touch_config_t 结构体主要成员**：

| 成员 | 说明 |
|------|------|
| `x_max` | X轴最大值 |
| `y_max` | Y轴最大值 |
| `rst_gpio_num` | 复位引脚（-1表示不使用） |
| `int_gpio_num` | 中断引脚（-1表示不使用） |
| `levels` | 中断电平触发方式 |
| `flags` | 配置标志 |

### esp_lcd_touch_read_data()

读取触摸数据。

```c
esp_err_t esp_lcd_touch_read_data(esp_lcd_touch_handle_t touch_handle);
```

### esp_lcd_touch_get_coordinates()

获取触摸坐标。

```c
esp_err_t esp_lcd_touch_get_coordinates(esp_lcd_touch_handle_t touch_handle,
                                         uint16_t *x, uint16_t *y,
                                         uint16_t *strength,
                                         uint8_t *num_points,
                                         uint16_t max_point_num);
```

## 代码示例

### 触摸检测与坐标读取

```c
#include "esp_lcd_touch.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "driver/i2c_master.h"
#include "esp_log.h"
#include <math.h>

static const char *TAG = "TOUCH";

// 触摸IC引脚定义
#define TOUCH_I2C_SCL_IO   9
#define TOUCH_I2C_SDA_IO   8
#define TOUCH_INT_GPIO     6          // 触摸中断引脚
#define TOUCH_RST_GPIO     5          // 触摸复位引脚
#define FT5x06_I2C_ADDR    0x38

// LCD分辨率
#define LCD_H_RES  480
#define LCD_V_RES  480

static esp_lcd_touch_handle_t touch_handle = NULL;
static SemaphoreHandle_t touch_sem = NULL;

// 触摸中断回调
static IRAM_ATTR bool touch_interrupt_cb(gpio_num_t gpio_num)
{
    BaseType_t xHigherPriorityTaskWoken = pdFALSE;
    xSemaphoreGiveFromISR(touch_sem, &xHigherPriorityTaskWoken);
    return (xHigherPriorityTaskWoken == pdTRUE);
}

/**
 * @brief 初始化触摸屏
 */
void touch_screen_init(void)
{
    // 1. 创建信号量用于触摸中断通知
    touch_sem = xSemaphoreCreateBinary();

    // 2. 配置触摸中断引脚
    gpio_config_t io_conf = {
        .pin_bit_mask = (1ULL << TOUCH_INT_GPIO),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .intr_type = GPIO_INTR_NEGEDGE,  // 下降沿触发
    };
    gpio_config(&io_conf);

    // 3. 安装GPIO中断服务
    gpio_install_isr_service(0);
    gpio_isr_handler_add(TOUCH_INT_GPIO, touch_interrupt_cb, NULL);

    // 4. 配置触摸驱动
    esp_lcd_touch_config_t touch_config = {
        .x_max = LCD_H_RES,
        .y_max = LCD_V_RES,
        .rst_gpio_num = TOUCH_RST_GPIO,
        .int_gpio_num = TOUCH_INT_GPIO,
        .levels = {
            .reset = 0,
            .interrupt = 0,
        },
        .flags = {
            .swap_xy = false,         // 是否交换XY轴
            .mirror_x = false,        // 是否镜像X轴
            .mirror_y = false,        // 是否镜像Y轴
        },
    };

    // 5. 创建I2C面板IO（复用已有I2C总线）
    esp_lcd_panel_io_handle_t tp_io_handle = NULL;
    esp_lcd_panel_io_i2c_config_t tp_io_config = ESP_LCD_PANEL_IO_I2C_FT5x06_CONFIG(
        FT5x06_I2C_ADDR,  // I2C地址
        {
            .dev_addr_length = I2C_ADDR_BIT_LEN_7,
            .scl_speed_hz = 400000,
        }
    );

    // 注意：此处需要已有I2C总线句柄
    // ESP_ERROR_CHECK(esp_lcd_new_panel_io_i2c(i2c_bus, &tp_io_config,
    //                                            &tp_io_handle));

    // 6. 创建触摸驱动
    ESP_ERROR_CHECK(esp_lcd_touch_new_i2c_ft5x06(tp_io_handle, &touch_config,
                                                    &touch_handle));

    ESP_LOGI(TAG, "触摸屏初始化完成");
}

/**
 * @brief 触摸事件处理任务
 */
void touch_task(void *pvParameters)
{
    uint16_t touch_x[5];
    uint16_t touch_y[5];
    uint16_t touch_strength[5];
    uint8_t touch_cnt = 0;

    while (1) {
        // 等待触摸中断
        if (xSemaphoreTake(touch_sem, portMAX_DELAY) == pdTRUE) {
            // 读取触摸数据
            esp_lcd_touch_read_data(touch_handle);

            // 获取触摸坐标
            esp_lcd_touch_get_coordinates(touch_handle, touch_x, touch_y,
                                           touch_strength, &touch_cnt, 5);

            if (touch_cnt > 0) {
                for (uint8_t i = 0; i < touch_cnt; i++) {
                    ESP_LOGI(TAG, "触摸点 %d: (%d, %d), 压力: %d",
                             i, touch_x[i], touch_y[i], touch_strength[i]);
                }
            }
        }
    }
}

void app_main(void)
{
    touch_screen_init();
    xTaskCreate(touch_task, "touch", 4096, NULL, 5, NULL);
}
```

### 触摸坐标校准示例

```c
// 校准点坐标（显示坐标）
typedef struct {
    uint16_t display_x;
    uint16_t display_y;
    uint16_t touch_x;
    uint16_t touch_y;
} calibration_point_t;

// 校准矩阵参数
typedef struct {
    float a, b, c, d, e, f;
} calibration_matrix_t;

/**
 * @brief 三点校准法计算校准矩阵
 */
void calculate_calibration(calibration_point_t *points,
                            calibration_matrix_t *matrix)
{
    float dx1 = points[1].display_x - points[0].display_x;
    float dx2 = points[2].display_x - points[0].display_x;
    float dy1 = points[1].display_y - points[0].display_y;
    float dy2 = points[2].display_y - points[0].display_y;
    float tx1 = points[1].touch_x - points[0].touch_x;
    float tx2 = points[2].touch_x - points[0].touch_x;
    float ty1 = points[1].touch_y - points[0].touch_y;
    float ty2 = points[2].touch_y - points[0].touch_y;

    float det = tx1 * ty2 - tx2 * ty1;

    matrix->a = (dx1 * ty2 - dx2 * ty1) / det;
    matrix->b = (dx2 * tx1 - dx1 * tx2) / det;
    matrix->c = (points[0].display_x - matrix->a * points[0].touch_x
                 - matrix->b * points[0].touch_y);
    matrix->d = (dy1 * ty2 - dy2 * ty1) / det;
    matrix->e = (dy2 * tx1 - dy1 * tx2) / det;
    matrix->f = (points[0].display_y - matrix->d * points[0].touch_x
                 - matrix->e * points[0].touch_y);
}

/**
 * @brief 使用校准矩阵转换触摸坐标
 */
void apply_calibration(calibration_matrix_t *matrix,
                        uint16_t touch_x, uint16_t touch_y,
                        uint16_t *display_x, uint16_t *display_y)
{
    *display_x = (uint16_t)(matrix->a * touch_x + matrix->b * touch_y
                            + matrix->c);
    *display_y = (uint16_t)(matrix->d * touch_x + matrix->e * touch_y
                            + matrix->f);
}
```

## 注意事项

> [!warning] 中断处理
> 触摸中断回调函数在==ISR上下文==中执行，应尽量简短。推荐使用信号量通知任务来处理触摸事件。

> [!note] 坐标轴方向
| 不同LCD和触摸屏的安装方向可能导致XY轴需要==交换或镜像==。通过 `flags.swap_xy`、`flags.mirror_x`、`flags.mirror_y` 配置。

> [!important] 多点触控
| FT5x06支持最多==5点触控==。使用 `esp_lcd_touch_get_coordinates()` 时，`max_point_num` 参数决定了获取的最大触点数。

> [!tip] 消抖处理
| 触摸屏可能产生==抖动==或误触发。建议在软件中加入消抖逻辑，例如连续多次读取确认触摸状态。

## 相关链接

- [[33-RGB显示屏]] — RGB显示屏基础
- [[35-摄像头实验]] — 下一章：摄像头实验

---

> 上一篇：[[33-RGB显示屏]] | 下一篇：[[35-摄像头实验]]
