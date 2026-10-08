# 实例讲解 · LED 闪烁（阶段 A）

> 这是「实例讲解」系列的第一篇，目标是让你第一次写代码时，**不仅知道代码怎么写，还知道它为什么能让灯亮**。
> 配套笔记：[10-LED实验](../笔记/正点原子ESP32-S3-IDF教程笔记/A-环境与基础外设/10-18-基础外设/10-LED实验.md)
> 适用开发板：**正点原子 DNESP32S3**（板载 LED 接 `GPIO1`，**低电平点亮**）

---

## 1. 现象（你会上电看到什么）

烧录后，板载 LED 以约 **1 Hz**（每秒一次）稳定闪烁：亮 0.5 秒 → 灭 0.5 秒 → 亮……循环不停。
串口监视器（115200 波特）没有报错，程序一直"活着"。

---

## 2. 最小可运行代码

```c
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"

#define LED_GPIO  GPIO_NUM_1   // 正点原子 ESP32-S3 板载 LED 引脚

void app_main(void)
{
    gpio_set_direction(LED_GPIO, GPIO_MODE_OUTPUT);   // ① 把引脚配置成输出

    while (1) {
        gpio_set_level(LED_GPIO, 0);                  // ② 输出低电平 → 点亮
        vTaskDelay(pdMS_TO_TICKS(500));                // ③ 延时 500ms，期间让出 CPU
        gpio_set_level(LED_GPIO, 1);                  // ④ 输出高电平 → 熄灭
        vTaskDelay(pdMS_TO_TICKS(500));                // ⑤ 再延时 500ms
    }
}
```

> 注意 `while(1)` 外面**没有** `return`。`app_main` 本身也是一个 FreeRTOS 任务（优先级 1），
> 只要这个循环不退出，它就不会结束。

---

## 3. 原理（这段代码凭什么让灯动）

### 3.1 为什么是 `GPIO_NUM_1` 且"低电平点亮"
正点原子板子的 LED0 一端接 GPIO1、另一端通过限流电阻接 **3.3V**。
因此 GPIO 输出 **低电平(0)** 时，两端有电压差 → 灯亮；输出**高电平(1)** 时两端等电位 → 灯灭。
这叫**低电平有效 / 灌电流驱动**。拿到任何新板子，先查原理图确认 LED 是"高有效"还是"低有效"，
否则你会写出"灯一直不亮"或"反过来闪"的代码。

仓库自带的 BSP 把这一细节封成了宏（`components/BSP/LED/led.h`）：
```c
#define LED0_GPIO_PIN   GPIO_NUM_1
#define LED0(x)         do { x ? gpio_set_level(LED0_GPIO_PIN, 1) \
                                : gpio_set_level(LED0_GPIO_PIN, 0); } while(0)
#define LED0_TOGGLE()   do { gpio_set_level(LED0_GPIO_PIN, \
                                !gpio_get_level(LED0_GPIO_PIN)); } while(0)
```
`led_init()` 用 `gpio_config_t` 一次性配置引脚（推荐正式工程用这种结构体方式，比 `gpio_set_direction` 更完整）。

### 3.2 `gpio_set_direction` / `gpio_set_level` 做了什么
- `gpio_set_direction()`：写 GPIO 外设的**方向寄存器**，决定这个引脚是输出（MCU 驱动它）还是输入（MCU 读它）。
- `gpio_set_level()`：写**输出数据寄存器**的对应位。硬件会把该位翻译成引脚上的真实电平。
- 这些函数本质是对寄存器操作的薄封装，比直接 `GPIO.out |= (1<<1)` 安全（会处理多核、掩码等）。

### 3.3 为什么用 `vTaskDelay` 而不是 `for` 死等
`vTaskDelay(ms)` 会把**当前任务挂起**指定的 tick 数，期间 CPU 去跑别的任务——这是 RTOS 的精髓。
如果你用 `for (volatile int i=0;i<1000000;i++)` 忙等，CPU 被你这一个任务**独占**，后面任何任务（包括 WiFi、系统任务）都卡死。
**在 ESP-IDF 里，任何超过几毫秒的延时都必须用 `vTaskDelay` 或其变体**，这是从"裸机思维"转向"系统思维"的第一课。

---

## 4. 改动实验（动手验证理解）

| # | 改什么 | 预期现象 | 验证的知识点 |
| - | :--- | :--- | :--- |
| ① | 把两个 `500` 都改成 `100` | 闪烁变快（约 5Hz） | 延时参数直接决定频率 |
| ② | 改成 `gpio_set_level(LED_GPIO, 1)` 恒亮 | 灯常亮不闪 | `while(1)` 里不翻转就不变 |
| ③ | 外接一个 LED 到 `GPIO_NUM_2`（串 220Ω 电阻到 GND） | 改 `#define` 后外接 LED 闪 | 任意 GPIO 都能当输出用 |
| ④ | 把 `vTaskDelay` 换成 `esp_rom_delay_us(500000)` | 灯闪，但**系统变卡**（串口打印变慢） | 忙等会霸占 CPU，证明①思维差异 |
| ⑤ | 删掉 `gpio_set_direction` 那一行直接 `set_level` | 灯可能不亮或行为异常 | 必须先配置方向寄存器 |

---

## 5. API 速查

| 函数 | 作用 | 常用参数 |
| :--- | :--- | :--- |
| `gpio_set_direction(gpio, mode)` | 设引脚方向 | `GPIO_MODE_OUTPUT` / `GPIO_MODE_INPUT` |
| `gpio_set_level(gpio, level)` | 输出高/低 | `1` 高 / `0` 低 |
| `gpio_get_level(gpio)` | 读当前电平 | 返回 `0` 或 `1` |
| `gpio_reset_pin(gpio)` | 复位为默认状态 | 初始化前清理旧配置 |
| `gpio_config(&cfg)` | 结构体方式一次性配置 | 含方向/上下拉/中断 |
| `vTaskDelay(pdMS_TO_TICKS(ms))` | 挂起任务 N 毫秒 | `pdMS_TO_TICKS` 把毫秒转 tick |

> 进阶：想精确控制电平变化时刻（比如 PWM 调光），别用 `vTaskDelay` 翻转，去看阶段 A 的 **18-硬件PWM** 笔记。
