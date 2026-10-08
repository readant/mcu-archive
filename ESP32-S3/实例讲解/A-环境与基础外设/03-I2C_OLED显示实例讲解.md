# A-03 I2C OLED 显示 · 实例讲解

> 对照源码：`Arduino/alientek-dnesp32s3/02-oled/oled_final/oled_final.ino`（U8g2 软件 I2C）
> 板子：正点原子 DNESP32S3 + 0.96" OLED（SSD1306，128×64，I2C 地址 `0x3C`）

## 一、现象

上电后 OLED 先显示开机画面（`OLED connected!` / `SCL=38 SDA=39` / `addr 0x3C SSD1306`），停留 1.5 秒；随后进入循环，实时刷新 `uptime`（运行秒数）和 `count`（自增计数）。这是"把变量显示到屏幕"的最小闭环。

## 二、最小可运行代码（Arduino 框架）

```cpp
#include <U8g2lib.h>

// 底部黄色排针丝印 SCL/SDA = GPIO38 / GPIO39（已用 i2c_scanner 实测核对）
#define SCL_PIN 38
#define SDA_PIN 39

// 软件 I2C：引脚可任意映射，不用占用硬件 I2C 总线
U8G2_SSD1306_128X64_NONAME_F_SW_I2C u8g2(U8G2_R0, SCL_PIN, SDA_PIN, U8X8_PIN_NONE);

unsigned long counter = 0;

void setup() {
  Serial.begin(115200);
  u8g2.begin();                       // 初始化 OLED（含 I2C 握手、清屏）
  u8g2.clearBuffer();                 // 清空显存
  u8g2.setFont(u8g2_font_7x14B_tr);  // 选字体
  u8g2.drawStr(0, 14, "OLED connected!");
  u8g2.sendBuffer();                 // 把显存推到屏幕
  delay(1500);
}

void loop() {
  char buf[28];
  u8g2.clearBuffer();                 // 每帧先清
  u8g2.setFont(u8g2_font_7x14B_tr);
  u8g2.drawStr(0, 14, "ESP32-S3 OLED");
  u8g2.setFont(u8g2_font_6x12_tr);
  snprintf(buf, sizeof(buf), "uptime: %lu s", millis() / 1000);
  u8g2.drawStr(0, 34, buf);
  snprintf(buf, sizeof(buf), "count : %lu", counter++);
  u8g2.drawStr(0, 50, buf);
  u8g2.sendBuffer();                 // 一次性刷新
}
```

## 三、原理

1. **I2C 是两根线**（SCL 时钟 + SDA 数据）的总线协议，OLED 作为从设备，地址 `0x3C`。ESP32 既有硬件 I2C（GPIO41/42 板内主总线，挂了 24C02/XL9555 等），也能用**软件 I2C**——任意 GPIO 模拟时序，这就是 `U8G2_..._SW_I2C` 的含义。
2. **关键接线事实**（例程里的注释是用 `i2c_scanner` 实测过的，别想当然）：底部黄色排针上丝印 `SCL/SDA` 的针 = 摄像头扩展总线 = **GPIO38/39**，按丝印接这里才是对的。GPIO41/42 是板内主 I2C，没引到这组排针。
3. **双缓冲模型**：U8g2 用 `clearBuffer()` 改显存、`sendBuffer()` 一次性刷屏。不要在循环里反复 `drawStr` 不 `sendBuffer`——那样屏幕不更新；也不要每画一笔都 `sendBuffer`——那会闪且慢。
4. **字体**：`u8g2_font_*` 是位图字体，占用 flash，按需选小号省空间。

## 四、改动实验

1. **换硬件 I2C**：把 `SW_I2C` 换成 `HW_I2C` 构造，引脚改 `U8X8_PIN_NONE, U8X8_PIN_NONE`（交给 `Wire` 默认 41/42），OLED 改接到板内 I2C 排针——理解软/硬件 I2C 区别。
2. **画图形**：加 `u8g2.drawCircle(64,32,20)`、`u8g2.drawBox(10,10,30,30)`、`u8g2.drawHLine(...)`，看基本图元。
3. **显示中文**：U8g2 默认不含中文字库（太大）。要中文得用 `u8g2_font_wqy*` 或切到 LVGL（见 D-01）——这是 OLED 显示中文的天然瓶颈。
4. **接摄像头冲突**：OV2640 也占 GPIO38/39，插摄像头时把 OLED 挪到任意空闲 IO（如 IO5/7），改两个宏即可。

## 五、API 速查

| 操作 | U8g2（Arduino） | ESP-IDF（等价思路） |
|---|---|---|
| 初始化 | `u8g2.begin()` | `i2c_master_init()` + OLED 驱动初始化 |
| 清显存 | `u8g2.clearBuffer()` | 清 framebuffer |
| 选字体 | `u8g2.setFont(u8g2_font_7x14B_tr)` | 字体数据由 GUI 库管理 |
| 画文字 | `u8g2.drawStr(x, y, "txt")` | `lv_label_set_text()`（见 D-01） |
| 刷屏 | `u8g2.sendBuffer()` | `disp_flush()` 回调 |

> 坑：屏幕不亮先别怀疑代码——90% 是 I2C 地址不对（0x3C 还是 0x3D）或 SCL/SDA 接反。先跑例程里的 `i2c_scanner` 确认地址和引脚。
