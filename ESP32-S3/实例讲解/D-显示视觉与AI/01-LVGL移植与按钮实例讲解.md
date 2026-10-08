# D-01 LVGL 图形界面移植 · 实例讲解

> 对照源码：`ESP-IDF-v5.3.x/02-扩展例程-IDF版/LVGL/01_lvgl_transplant/main/APP/lvgl_demo.c`
> LVGL 是嵌入式圈最主流的开源 GUI 库，做按钮、滑块、图表、中文菜单全靠它（比裸 TFT_eSPI 画图省力 10 倍）。

## 一、现象

程序初始化 LVGL 后，屏幕上出现一个**可交互的图形界面**：有按钮（点一下有按下态、能触发回调）、有文字标签、背景可刷新。串口/触摸操作能实时改变界面——这就是"嵌入式 GUI"的样子，而不是 A-04 那种纯代码画图。

## 二、最小可运行代码（ESP-IDF 框架）

```c
#include "lvgl.h"
#include "lv_port_disp.h"   // 显示接口（你移植时实现：把 LVGL 的 buf 刷到屏）
#include "lv_port_indev.h"  // 输入接口（触摸/按键，可选）

void lvgl_demo(void) {
    lv_init();                 // ① 初始化 LVGL 核心
    lv_port_disp_init();       // ② 绑定显示屏（必须在 lv_init 之后）
    lv_port_indev_init();      // ③ 绑定触摸/按键输入（可选但交互必备）

    // 创建一个按钮 + 标签
    lv_obj_t *btn = lv_btn_create(lv_scr_act());     // 在当前屏幕建按钮
    lv_obj_align(btn, LV_ALIGN_CENTER, 0, 0);
    lv_obj_t *label = lv_label_create(btn);
    lv_label_set_text(label, "Click me");

    // 按钮被点击时触发的回调
    lv_obj_add_event_cb(btn, [](void* e) {
        lv_label_set_text(label, "Pressed!");        // 改文字，界面自动重绘
    }, LV_EVENT_CLICKED, NULL);

    // 一个独立任务里周期性调用 LVGL 的"心跳"
    //（例程里通常 xTaskCreate 一个 lvgl_task，每 5ms 调一次下面这行）
    // lv_timer_handler();
}

// lvgl_task 任务体（关键！LVGL 不是自动跑的，要有人定时喂它）
void lvgl_task(void *pv) {
    while (1) {
        lv_timer_handler();                  // 处理动画/重绘/事件
        vTaskDelay(pdMS_TO_TICKS(5));        // 约 200Hz 的 GUI 心跳
    }
}
```

## 三、原理

1. **LVGL 是"对象树 + 定时器驱动"**：你创建按钮/标签这些**对象（obj）**，改它们的属性（文字、位置、颜色），LVGL 在 `lv_timer_handler()` 里统一计算"哪些区域需要重绘"并调用你移植时实现的 `flush` 函数刷到屏。你**不用手动清屏/重画**。
2. **移植三件套**：`lv_init()` + `lv_port_disp_init()`（把 LVGL 的绘图缓冲对接到你的 TFT/SPI 屏）+ `lv_port_indev_init()`（对接触摸 IC）。正点原子例程已经把这俩 port 文件写好，你基本只改引脚。
3. **必须有人喂心跳**：`lv_timer_handler()` 不会自己跑。例程单独建一个任务每 5ms 调一次，负责动画推进和事件分发。忘了这步，界面就是死的、点了没反应——这是新手最常踩的坑。
4. **事件回调是 LVGL 的灵魂**：`lv_obj_add_event_cb(btn, cb, LV_EVENT_CLICKED, NULL)` 把"被点击"绑定到一个函数，函数里改对象属性即可。比在 `loop` 里轮询"按钮是否按下"优雅太多。

## 四、改动实验

1. **加滑块控制 LED 亮度**：用 `lv_slider_create` 建滑块，`LV_EVENT_VALUE_CHANGED` 回调里读取 `lv_slider_get_value` 并写到 PWM（接 A 阶段之外的 PWM 外设）——做"界面调硬件"闭环。
2. **显示中文**：LVGL 支持用字体工具把中文字库（如 16px 全汉字）编译进 flash，再 `lv_obj_set_style_text_font`。这是 OLED（A-03）做不到的，也是选 LVGL 的主因。
3. **图表实时曲线**：`lv_chart_add_series` + 定时 `lv_chart_set_next_value`，把传感器数据画成滚动曲线，秒变"仪器仪表"。
4. **省内存**：LVGL 默认开双缓冲吃 PSRAM，DNESP32S3 的 8MB PSRAM 正好够；若换无 PSRAM 的板子，要调小 `LV_MEM_SIZE` 和缓冲行数。

## 五、API 速查

| 函数 | 作用 |
|---|---|
| `lv_init()` | 初始化 LVGL 核心 |
| `lv_port_disp_init()` / `lv_port_indev_init()` | 绑显示 / 输入（移植时实现） |
| `lv_scr_act()` | 获取当前屏幕对象 |
| `lv_btn_create / lv_label_create(obj)` | 建按钮 / 标签（挂在 obj 下） |
| `lv_label_set_text(label, "txt")` | 改文字，自动重绘 |
| `lv_obj_add_event_cb(obj, cb, LV_EVENT_xxx, NULL)` | 绑定事件回调 |
| `lv_timer_handler()` | GUI 心跳，需定时调用 |

> 坑①：**忘了 `lv_timer_handler` 任务** → 界面卡死、按钮无响应，这是 90% "LVGL 跑不起来"的真凶。
> 坑②：显示错位/花屏先看 `lv_port_disp_init` 里屏幕分辨率、色彩格式（RGB565）、SPI 引脚是否和硬件一致。
> 坑③：中文显示要先生成字库，直接 `lv_label_set_text(label, "中文")` 会显示方块。
