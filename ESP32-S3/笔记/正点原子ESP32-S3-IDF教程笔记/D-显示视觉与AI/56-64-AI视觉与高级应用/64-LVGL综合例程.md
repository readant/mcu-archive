---
title: 第64章 LVGL综合例程
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - LVGL
  - GUI
  - 图形界面
  - 显示屏
aliases:
  - LVGL
  - 图形界面
  - GUI开发
  - LVGL综合例程
---

# 第64章 LVGL综合例程

## 概述

LVGL（Light and Versatile Graphics Library）是一个免费开源的==嵌入式图形库==，提供了丰富的GUI控件和强大的样式系统。ESP32-S3凭借其高性能和PSRAM支持，可以流畅运行LVGL图形界面。

本章基于正点原子ESP32-S3开发板，介绍LVGL的核心概念、常用控件和ESP32-S3集成方法。

## 核心知识点

### LVGL介绍

LVGL是用C语言编写的嵌入式图形库，主要特性：

| 特性 | 说明 |
|------|------|
| ==开源免费== | MIT许可证，可商用 |
| ==丰富控件== | 按钮、标签、滑块、图表、下拉列表等 |
| ==样式系统== | 支持渐变、圆角、阴影、动画等 |
| ==多语言== | 内置Unicode支持和多语言切换 |
| ==低资源== | 最低只需64KB Flash和16KB RAM |
| ==跨平台== | 支持多种MCU和显示驱动 |
| ==触摸支持== | 支持电阻屏和电容屏 |

### LVGL v8/v9特性

> [!note] LVGL版本
> - ==LVGL v8==：稳定版本，API成熟，文档完善，社区资源丰富
> - ==LVGL v9==：最新版本，改进了内部架构，更好的性能和内存管理
>
> 正点原子教程基于LVGL v8，以下内容以v8 API为主。

### 核心概念

```mermaid
graph TD
    A[Display<br/>显示设备] --> B[Screen<br/>屏幕]
    B --> C[Object/Widget<br/>控件对象]
    C --> D[Label<br/>标签]
    C --> E[Button<br/>按钮]
    C --> F[Slider<br/>滑块]
    C --> G[Chart<br/>图表]
    C --> H[Dropdown<br/>下拉列表]
    C --> I[Table<br/>表格]
    C --> J[List<br/>列表]
    C --> K[Style<br/>样式]
    C --> L[Event<br/>事件]
```

| 概念 | 说明 |
|------|------|
| ==Display== | 显示设备抽象，管理显示缓冲区和刷新 |
| ==Screen== | 屏幕，控件的容器，可以有多个屏幕 |
| ==Object/Widget== | 控件对象，所有UI元素都是Object |
| ==Style== | 样式，控制控件的外观（颜色、字体、边框等） |
| ==Event== | 事件，用户交互的回调机制 |

### 常用控件

| 控件 | 类名 | 说明 |
|------|------|------|
| ==Label== | `lv_label` | 文本标签，显示静态或动态文本 |
| ==Button== | `lv_btn` | 按钮，支持点击事件 |
| ==Slider== | `lv_slider` | 滑块，用于数值调节 |
| ==Chart== | `lv_chart` | 图表，支持折线图和柱状图 |
| ==Dropdown== | `lv_dropdown` | 下拉列表 |
| ==List== | `lv_list` | 列表控件 |
| ==Table== | `lv_table` | 表格控件 |
| ==Bar== | `lv_bar` | 进度条 |
| ==Switch== | `lv_switch` | 开关控件 |
| ==Arc== | `lv_arc` | 弧形仪表 |
| ==Led== | `lv_led` | LED指示灯 |
| ==Spinner== | `lv_spinner` | 加载动画 |
| ==Image== | `lv_img` | 图片显示 |
| ==Canvas== | `lv_canvas` | 画布（自定义绘图） |
| ==Keyboard== | `lv_keyboard` | 虚拟键盘 |
| ==Meter== | `lv_meter` | 仪表盘 |

### 样式系统

LVGL的样式系统非常灵活，可以精确控制控件外观：

```c
/* 创建样式 */
static lv_style_t style_btn;

lv_style_init(&style_btn);
lv_style_set_bg_color(&style_btn, lv_color_hex(0x2196F3));  // 背景色
lv_style_set_bg_opa(&style_btn, LV_OPA_COVER);              // 背景不透明
lv_style_set_radius(&style_btn, 10);                         // 圆角
lv_style_set_border_width(&style_btn, 2);                    // 边框宽度
lv_style_set_border_color(&style_btn, lv_color_white());     // 边框颜色
lv_style_set_shadow_width(&style_btn, 10);                   // 阴影
lv_style_set_text_color(&style_btn, lv_color_white());       // 文字颜色
lv_style_set_pad_all(&style_btn, 10);                        // 内边距

/* 应用样式 */
lv_obj_add_style(btn, &style_btn, 0);
```

### 事件处理

```c
/* 事件回调函数 */
static void btn_event_handler(lv_event_t *e)
{
    lv_event_code_t code = lv_event_get_code(e);
    lv_obj_t *btn = lv_event_get_target(e);

    if (code == LV_EVENT_CLICKED) {
        ESP_LOGI(TAG, "按钮被点击!");
    } else if (code == LV_EVENT_VALUE_CHANGED) {
        int value = lv_event_get_value(e);
        ESP_LOGI(TAG, "值改变: %d", value);
    }
}

/* 注册事件 */
lv_obj_add_event_cb(btn, btn_event_handler, LV_EVENT_ALL, NULL);
```

### LVGL与ESP32-S3的集成

LVGL需要以下组件才能在ESP32-S3上运行：

| 组件 | 说明 |
|------|------|
| ==显示驱动== | SPI/I2C接口的LCD或OLED驱动 |
| ==显示缓冲区== | 存储待显示的像素数据 |
| ==心跳计时== | 定时调用 `lv_tick_inc()` |
| ==任务处理== | 在主循环中调用 `lv_timer_handler()` |
| ==输入设备== | 触摸屏驱动（可选） |

## 关键API函数

### lv_init() - 初始化LVGL

```c
/**
 * @brief 初始化LVGL库
 *
 * 必须在使用任何LVGL函数之前调用
 */
void lv_init(void);
```

### lv_disp_draw_buf_init() - 初始化显示缓冲区

```c
/**
 * @brief 初始化显示缓冲区
 *
 * @param draw_buf  显示缓冲区
 * @param buf1      缓冲区1
 * @param buf2      缓冲区2（双缓冲，可为NULL）
 * @param buf_size  缓冲区大小（字节数）
 */
void lv_disp_draw_buf_init(lv_disp_draw_buf_t *draw_buf,
                           void *buf1, void *buf2,
                           uint32_t buf_size);
```

> [!tip] 缓冲区大小建议
> - 单缓冲：`width * 10` 像素（如320x10 = 3200字节）
> - 双缓冲：`width * height / 10` 像素（如320x24 = 7680字节）
> - 全缓冲：`width * height * color_depth / 8` 字节（需要PSRAM）

### lv_disp_drv_register() - 注册显示驱动

```c
/**
 * @brief 注册显示驱动
 *
 * @param driver  显示驱动
 * @return lv_disp_t* 显示设备
 */
lv_disp_t *lv_disp_drv_register(lv_disp_drv_t *driver);

/* 显示驱动配置示例 */
static void disp_flush_cb(lv_disp_drv_t *drv, const lv_area_t *area,
                           lv_color_t *color_p)
{
    /* 将color_p中的像素数据发送到LCD */
    int32_t w = area->x2 - area->x1 + 1;
    int32_t h = area->y2 - area->y1 + 1;

    /* 调用LCD驱动发送数据 */
    lcd_send_data(area->x1, area->y1, w, h, color_p);

    /* 通知LVGL刷新完成 */
    lv_disp_flush_ready(drv);
}

static lv_disp_drv_t disp_drv;
lv_disp_drv_init(&disp_drv);
disp_drv.hor_res = 320;                    // 水平分辨率
disp_drv.ver_res = 240;                    // 垂直分辨率
disp_drv.flush_cb = disp_flush_cb;         // 刷新回调
disp_drv.draw_buf = &draw_buf;             // 显示缓冲区
disp_drv.user_data = NULL;
lv_disp_drv_register(&disp_drv);
```

### lv_tick_inc() - 心跳计时

```c
/**
 * @brief LVGL心跳计时
 *
 * 必须定期调用（建议每1ms调用一次）
 * @param tick_period  距离上次调用的毫秒数
 */
void lv_tick_inc(uint32_t tick_period);
```

### lv_timer_handler() - LVGL任务处理

```c
/**
 * @brief LVGL任务处理
 *
 * 必须在主循环中定期调用（建议每5ms调用一次）
 * 处理UI刷新、动画、事件等
 */
void lv_timer_handler(void);
```

### lv_obj_create() - 创建对象

```c
/**
 * @brief 创建基础对象
 *
 * @param parent  父对象（NULL表示当前屏幕）
 * @return lv_obj_t* 创建的对象
 */
lv_obj_t *lv_obj_create(lv_obj_t *parent);
```

### lv_label_set_text() - 设置文本

```c
/**
 * @brief 创建标签
 */
lv_obj_t *lv_label_create(lv_obj_t *parent);

/**
 * @brief 设置标签文本
 */
void lv_label_set_text(lv_obj_t *label, const char *text);

/**
 * @brief 设置标签文本（格式化）
 */
void lv_label_set_text_fmt(lv_obj_t *label, const char *fmt, ...);
```

### lv_btn_create() - 创建按钮

```c
/**
 * @brief 创建按钮
 */
lv_obj_t *lv_btn_create(lv_obj_t *parent);
```

## 代码示例

### LVGL初始化 + 创建简单GUI界面

```c
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "lvgl.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_vendor.h"
#include "esp_lcd_panel_ops.h"

static const char *TAG = "LVGL_DEMO";

/* 显示参数 */
#define LCD_H_RES      320
#define LCD_V_RES      240
#define LVGL_TICK_MS   1
#define LVGL_TASK_MS   5

/* 显示缓冲区（使用PSRAM） */
#define DRAW_BUF_SIZE  (LCD_H_RES * 20 * sizeof(lv_color_t))
static lv_disp_draw_buf_t draw_buf;
static lv_color_t *buf1 = NULL;
static lv_color_t *buf2 = NULL;

/* 全局变量 */
static int counter = 0;
static lv_obj_t *counter_label = NULL;

/**
 * @brief LCD刷新回调
 */
static void disp_flush_cb(lv_disp_drv_t *drv, const lv_area_t *area,
                           lv_color_t *color_p)
{
    int32_t w = area->x2 - area->x1 + 1;
    int32_t h = area->y2 - area->y1 + 1;

    /* 将像素数据发送到LCD */
    // lcd_panel_draw_bitmap(area->x1, area->y1, w, h, color_p);

    lv_disp_flush_ready(drv);
}

/**
 * @brief 按钮点击事件回调
 */
static void btn_increment_cb(lv_event_t *e)
{
    lv_event_code_t code = lv_event_get_code(e);
    if (code == LV_EVENT_CLICKED) {
        counter++;
        lv_label_set_text_fmt(counter_label, "Count: %d", counter);
        ESP_LOGI(TAG, "计数器: %d", counter);
    }
}

static void btn_decrement_cb(lv_event_t *e)
{
    lv_event_code_t code = lv_event_get_code(e);
    if (code == LV_EVENT_CLICKED) {
        counter--;
        lv_label_set_text_fmt(counter_label, "Count: %d", counter);
        ESP_LOGI(TAG, "计数器: %d", counter);
    }
}

static void btn_reset_cb(lv_event_t *e)
{
    lv_event_code_t code = lv_event_get_code(e);
    if (code == LV_EVENT_CLICKED) {
        counter = 0;
        lv_label_set_text_fmt(counter_label, "Count: %d", counter);
        ESP_LOGI(TAG, "计数器已重置");
    }
}

/**
 * @brief 创建GUI界面
 */
static void create_gui(void)
{
    /* 获取当前活动屏幕 */
    lv_obj_t *scr = lv_scr_act();
    lv_obj_set_style_bg_color(scr, lv_color_hex(0x1A1A2E), 0);

    /* ===== 标题 ===== */
    lv_obj_t *title = lv_label_create(scr);
    lv_label_set_text(title, "ESP32-S3 LVGL Demo");
    lv_obj_set_style_text_color(title, lv_color_hex(0xE94560), 0);
    lv_obj_set_style_text_font(title, &lv_font_montserrat_20, 0);
    lv_obj_align(title, LV_ALIGN_TOP_MID, 0, 10);

    /* ===== 计数器标签 ===== */
    counter_label = lv_label_create(scr);
    lv_label_set_text(counter_label, "Count: 0");
    lv_obj_set_style_text_color(counter_label, lv_color_white(), 0);
    lv_obj_set_style_text_font(counter_label, &lv_font_montserrat_24, 0);
    lv_obj_align(counter_label, LV_ALIGN_CENTER, 0, -20);

    /* ===== 按钮样式 ===== */
    static lv_style_t style_btn;
    lv_style_init(&style_btn);
    lv_style_set_bg_color(&style_btn, lv_color_hex(0x16213E));
    lv_style_set_bg_opa(&style_btn, LV_OPA_COVER);
    lv_style_set_radius(&style_btn, 10);
    lv_style_set_border_width(&style_btn, 2);
    lv_style_set_text_color(&style_btn, lv_color_white());
    lv_style_set_text_font(&style_btn, &lv_font_montserrat_18);
    lv_style_set_pad_ver(&style_btn, 15);
    lv_style_set_pad_hor(&style_btn, 30);

    static lv_style_t style_btn_green;
    lv_style_init(&style_btn_green);
    lv_style_set_bg_color(&style_btn_green, lv_color_hex(0x0F3460));
    lv_style_set_radius(&style_btn_green, 10);
    lv_style_set_border_width(&style_btn_green, 2);
    lv_style_set_text_color(&style_btn_green, lv_color_white());
    lv_style_set_text_font(&style_btn_green, &lv_font_montserrat_18);
    lv_style_set_pad_ver(&style_btn_green, 15);
    lv_style_set_pad_hor(&style_btn_green, 30);

    /* ===== 加号按钮 ===== */
    lv_obj_t *btn_inc = lv_btn_create(scr);
    lv_obj_add_style(btn_inc, &style_btn, 0);
    lv_obj_add_style(btn_inc, &style_btn_green, LV_STATE_PRESSED);
    lv_obj_align(btn_inc, LV_ALIGN_BOTTOM_LEFT, 30, -30);
    lv_obj_add_event_cb(btn_inc, btn_increment_cb, LV_EVENT_CLICKED, NULL);

    lv_obj_t *btn_inc_label = lv_label_create(btn_inc);
    lv_label_set_text(btn_inc_label, "+");
    lv_obj_center(btn_inc_label);

    /* ===== 减号按钮 ===== */
    lv_obj_t *btn_dec = lv_btn_create(scr);
    lv_obj_add_style(btn_dec, &style_btn, 0);
    lv_obj_add_style(btn_dec, &style_btn_green, LV_STATE_PRESSED);
    lv_obj_align(btn_dec, LV_ALIGN_BOTTOM_RIGHT, -30, -30);
    lv_obj_add_event_cb(btn_dec, btn_decrement_cb, LV_EVENT_CLICKED, NULL);

    lv_obj_t *btn_dec_label = lv_label_create(btn_dec);
    lv_label_set_text(btn_dec_label, "-");
    lv_obj_center(btn_dec_label);

    /* ===== 重置按钮 ===== */
    lv_obj_t *btn_reset = lv_btn_create(scr);
    lv_obj_add_style(btn_reset, &style_btn, 0);
    lv_obj_align(btn_reset, LV_ALIGN_BOTTOM_MID, 0, -30);
    lv_obj_add_event_cb(btn_reset, btn_reset_cb, LV_EVENT_CLICKED, NULL);

    lv_obj_t *btn_reset_label = lv_label_create(btn_reset);
    lv_label_set_text(btn_reset_label, "Reset");
    lv_obj_center(btn_reset_label);

    /* ===== 状态栏 ===== */
    lv_obj_t *status = lv_label_create(scr);
    lv_label_set_text(status, "ESP32-S3 | LVGL v8");
    lv_obj_set_style_text_color(status, lv_color_hex(0x888888), 0);
    lv_obj_set_style_text_font(status, &lv_font_montserrat_12, 0);
    lv_obj_align(status, LV_ALIGN_BOTTOM_MID, 0, -5);
}

/**
 * @brief LVGL心跳定时器回调
 */
static void lvgl_tick_cb(void *arg)
{
    lv_tick_inc(LVGL_TICK_MS);
}

/**
 * @brief LVGL任务处理任务
 */
static void lvgl_task(void *pvParameters)
{
    ESP_LOGI(TAG, "LVGL任务已启动");

    while (1) {
        lv_timer_handler();
        vTaskDelay(pdMS_TO_TICKS(LVGL_TASK_MS));
    }
}

/**
 * @brief 初始化LVGL
 */
void lvgl_init_example(void)
{
    /* 1. 初始化LVGL */
    lv_init();

    /* 2. 分配显示缓冲区 */
    buf1 = heap_caps_malloc(DRAW_BUF_SIZE, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    buf2 = heap_caps_malloc(DRAW_BUF_SIZE, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);

    if (!buf1 || !buf2) {
        ESP_LOGE(TAG, "显示缓冲区分配失败");
        return;
    }

    lv_disp_draw_buf_init(&draw_buf, buf1, buf2, DRAW_BUF_SIZE);

    /* 3. 初始化显示驱动 */
    static lv_disp_drv_t disp_drv;
    lv_disp_drv_init(&disp_drv);
    disp_drv.hor_res = LCD_H_RES;
    disp_drv.ver_res = LCD_V_RES;
    disp_drv.flush_cb = disp_flush_cb;
    disp_drv.draw_buf = &draw_buf;
    lv_disp_drv_register(&disp_drv);

    /* 4. 启动心跳定时器 */
    const esp_timer_create_args_t tick_timer_args = {
        .callback = &lvgl_tick_cb,
        .name = "lvgl_tick"
    };
    esp_timer_handle_t tick_timer;
    esp_timer_create(&tick_timer_args, &tick_timer);
    esp_timer_start_periodic(tick_timer, LVGL_TICK_MS * 1000);

    /* 5. 创建GUI界面 */
    create_gui();

    /* 6. 创建LVGL任务 */
    xTaskCreate(lvgl_task, "lvgl", 8192, NULL, 5, NULL);

    ESP_LOGI(TAG, "LVGL初始化完成");
}

void app_main(void)
{
    /* 初始化LCD硬件 */
    // lcd_init();  // 参见LCD驱动初始化代码

    /* 初始化LVGL */
    lvgl_init_example();
}
```

## 注意事项

> [!warning] lv_timer_handler()调用频率
> `lv_timer_handler()` 必须在==主循环中定期调用==（建议每5ms一次）。它负责处理：
> 1. UI刷新和重绘
> 2. 动画更新
> 3. 事件分发
> 4. 输入设备处理
>
> 如果调用间隔过长，UI会卡顿；如果调用过于频繁，会浪费CPU资源。

> [!important] 显示缓冲区配置
> 显示缓冲区的大小直接影响刷新性能：
> - ==小缓冲区==：内存占用少，但刷新速度慢（逐行刷新）
> - ==大缓冲区==：刷新速度快，但内存占用大
> - ==双缓冲==：使用两个缓冲区交替刷新，效果最流畅
> - 建议使用==PSRAM==分配缓冲区以节省内部SRAM

> [!tip] 内存优化
> ESP32-S3的内部SRAM有限，LVGL优化建议：
> 1. 使用 `lv_mem_monitor()` 监控LVGL内存使用
> 2. 将LVGL内存池配置到PSRAM
> 3. 减少同时显示的控件数量
> 4. 使用较小的字体
> 5. 避免频繁创建和销毁控件

> [!note] 线程安全
> LVGL不是线程安全的，==所有LVGL API调用必须在同一个任务中执行==。如果其他任务需要更新UI，可以通过消息队列或事件标志通知LVGL任务进行更新。

> [!warning] 与FreeRTOS任务优先级
> LVGL任务的优先级应适当设置：
> - 不要设置过高，否则会饿死其他任务
> - 不要设置过低，否则UI会卡顿
> - 建议设置为==中等优先级==（如5），高于普通任务但低于关键任务

## 相关笔记

- [[63-运动侦测]] - 运动侦测
- [[ESP32-S3-学习笔记MOC]] - 学习笔记总览

---

> 上一篇：[[63-运动侦测]] | 下一篇：[[ESP32-S3-学习笔记MOC]]
