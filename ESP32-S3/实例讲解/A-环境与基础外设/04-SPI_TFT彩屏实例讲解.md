# A-04 SPI TFT 彩屏 · 实例讲解

> 对照源码：`Arduino/alientek-dnesp32s3/03-tft/TFT1/TFT1.ino`（TFT_eSPI + Sprite 双缓冲）
> 屏幕：ST7789 驱动，240×320，正点原子 3.5" 触摸屏排针接法

## 一、现象

下载后 TFT 屏显示一幅**流畅的粒子动画 + 彩虹渐变背景**：背景色随帧号缓慢流动，60 个彩色粒子在屏上反弹，顶部有实时 FPS 文字。整体很顺滑——关键在"Sprite 双缓冲"。

## 二、最小可运行代码（Arduino 框架）

```cpp
/*
 * 接线（正点原子 DNESP32S3 排针）：
 *   DC=GPIO7, SCK=GPIO18, SDA(=MOSI)=GPIO16, CS=GPIO10
 */
#include <TFT_eSPI.h>

TFT_eSPI tft = TFT_eSPI();
TFT_eSprite sprite = TFT_eSprite(&tft);   // 双缓冲精灵（离屏画好再贴上去）

#define NUM_PARTICLES 60
int8_t px[NUM_PARTICLES], py[NUM_PARTICLES];
int8_t pvx[NUM_PARTICLES], pvy[NUM_PARTICLES];
uint16_t pcolor[NUM_PARTICLES];

void setup() {
  Serial.begin(115200);
  tft.init();
  tft.setRotation(0);
  tft.fillScreen(TFT_BLACK);
  sprite.createSprite(240, 320);          // 在 RAM/PSRAM 建一块和屏幕一样大的离屏缓冲

  randomSeed(analogRead(0));
  for (int i = 0; i < NUM_PARTICLES; i++) {
    px[i] = random(20, 220); py[i] = random(40, 300);
    pvx[i] = random(-3, 4);  pvy[i] = random(-3, 4);
    pcolor[i] = tft.color565(random(0,255), random(50,200), random(100,255));
  }
}

void loop() {
  // 1. 彩虹背景渐变（画在 sprite 上，不是直接画屏幕）
  static unsigned long frame = 0;
  for (int y = 0; y < 320; y += 2) {
    uint16_t c = tft.color565((y + frame) % 256, 128, 255 - ((y + frame) % 256));
    sprite.drawFastHLine(0, y, 240, c);
    sprite.drawFastHLine(0, y+1, 240, c);
  }
  // 2. 更新并画粒子
  for (int i = 0; i < NUM_PARTICLES; i++) {
    px[i] += pvx[i]; py[i] += pvy[i];
    if (px[i] < 0 || px[i] > 240) pvx[i] = -pvx[i];
    if (py[i] < 0 || py[i] > 320) pvy[i] = -pvy[i];
    sprite.fillCircle(px[i], py[i], 3, pcolor[i]);
  }
  // 3. 把整块离屏缓冲一次性贴到屏幕
  sprite.pushSprite(0, 0);
  frame++;
}
```

## 三、原理

1. **SPI 是四线高速总线**（SCK 时钟、MOSI=SDA 主出、CS 片选、DC 数据/命令切换），比 I2C 快得多，所以彩屏用 SPI。接线里 `SDA` 实际是 MOSI（很多屏丝印混用名字）。
2. **为什么用 Sprite（双缓冲）**：如果每画一个粒子都直接 `tft.fillCircle`，屏幕会一帧内"边画边显示"，肉眼看到撕裂/闪烁。Sprite 是在另一块内存（RAM 或 PSRAM）里**先把整帧画完**，再 `pushSprite(0,0)` 一次贴上去——这就是游戏/动画不闪的秘诀。
3. **color565**：TFT 用 16 位色（R5G6B5），`color565(r,g,b)` 把 8 位三原色压成 16 位。
4. **PSRAM**：240×320×2 字节 ≈ 150KB，普通 RAM 放不下，`createSprite` 会优先用 PSRAM（DNESP32S3 自带 8MB），放不下才用 RAM——这也是 ESP32-S3 比 S3 之前型号适合做屏的原因。

## 四、改动实验

1. **去掉双缓冲对比**：把 `sprite.xxx` 全部改成 `tft.xxx`、`sprite.pushSprite` 删掉，看动画是否撕裂闪烁——直观理解双缓冲价值。
2. **加触摸**：正点原子屏带 XPT2046 触摸，接 `TFT_eSPI` 的触摸引脚后，用 `tft.getTouch(&x,&y)` 让粒子被手指"推开"。
3. **降帧率**：在 `loop` 末尾加 `delay(50)`，FPS 掉到 20，画面变卡——理解刷新率与流畅度关系。
4. **升級 UI**：纯 `TFT_eSPI` 画图适合做仪表盘，但要做按钮/滑动条/中文菜单，切到 LVGL（D-01）更省力。

## 五、API 速查

| 操作 | TFT_eSPI（Arduino） | 说明 |
|---|---|---|
| 初始化 | `tft.init()` / `tft.setRotation(0)` | 0–3 四个方向 |
| 清屏 | `tft.fillScreen(TFT_BLACK)` | 16 位色常量 |
| 画圆/方块/线 | `tft.fillCircle / fillRect / drawFastHLine` | 直接画到屏 |
| 16 位色 | `tft.color565(r,g,b)` | R5G6B5 |
| 双缓冲 | `TFT_eSprite sp(&tft); sp.createSprite(w,h); sp.pushSprite(x,y)` | 离屏画好再贴 |
| 触摸 | `tft.getTouch(&x,&y)` | 需接 XPT2046 |

> 坑：屏白屏/花屏先看接线——ST7789 的 DC（命令/数据）和 RST（复位）最容易接错；其次确认 `TFT_eSPI/User_Setup.h` 里型号选的是 ST7789 且引脚和硬件一致。
