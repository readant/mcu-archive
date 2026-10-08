---
title: C51-GPIO与流水灯实战
date: 2026-04-22
tags:
  - 51单片机
  - C51
  - GPIO
  - 流水灯
  - LED
  - 按键
aliases:
  - GPIO编程
  - 流水灯
---

# GPIO 与流水灯实战

> [!abstract] 这篇讲什么
> 从点亮一个LED到实现==八路流水灯==，再到按键检测和蜂鸣器控制。这是你学51单片机的==第一个实战项目==。
>
> **前置**：[[C51-SFR与寄存器声明]] | **下一步**：[[C51-中断函数语法]]

---

## 🎯 一句话理解GPIO

> [!tip] 通俗理解
> GPIO = General Purpose Input/Output = 通用输入输出引脚。
> 简单说就是单片机上的"手"和"眼睛"：
> - **输出**（Output）= "手"：控制LED亮灭、驱动蜂鸣器、开关继电器
> - **输入**（Input）= "眼睛"：读取按键状态、接收传感器信号

---

## 一、先上手：点亮一个LED

### 1.1 硬件连接

```
51单片机 P1.0 ────[330Ω电阻]──── LED正极 ── GND
                                （低电平点亮）
```

> [!note] LED接法
> - ==低电平驱动==（推荐）：P1.0=0 时LED亮，P1.0=1 时LED灭
> - 高电平驱动：P1.0=1 时LED亮，但51的P1口驱动能力弱

### 1.2 代码

```c
#include <reg51.h>

sbit LED = P1^0;        // 给P1.0起名叫LED

void main() {
    LED = 0;            // LED亮
    // LED = 1;         // LED灭
    while(1) {}         // 程序不能结束！
}
```

---

## 二、LED闪烁

### 2.1 延时函数

```c
// 简单延时函数（12MHz晶振）
void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}
```

> [!tip] 延时原理
> 单片机执行空循环需要时间。`j` 从110减到0大约需要1ms（12MHz晶振）。
> 这是最简单的延时方法，但==不精确==。精确延时要用定时器（见 [[C51-定时器计数器实战]]）。

### 2.2 闪烁代码

```c
#include <reg51.h>

sbit LED = P1^0;

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    while(1) {
        LED = 0;            // 亮
        delay_ms(500);      // 等500ms
        LED = 1;            // 灭
        delay_ms(500);      // 等500ms
    }
}
```

---

## 三、⭐ 八路流水灯（重点）

### 3.1 硬件连接

```
P1.0 ──[330Ω]── LED1 ── GND
P1.1 ──[330Ω]── LED2 ── GND
P1.2 ──[330Ω]── LED3 ── GND
P1.3 ──[330Ω]── LED4 ── GND
P1.4 ──[330Ω]── LED5 ── GND
P1.5 ──[330Ω]── LED6 ── GND
P1.6 ──[330Ω]── LED7 ── GND
P1.7 ──[330Ω]── LED8 ── GND
```

### 3.2 方法一：位操作法（最直观）

```c
#include <reg51.h>

sbit LED1 = P1^0;
sbit LED2 = P1^1;
sbit LED3 = P1^2;
sbit LED4 = P1^3;
sbit LED5 = P1^4;
sbit LED6 = P1^5;
sbit LED7 = P1^6;
sbit LED8 = P1^7;

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    while(1) {
        // 依次点亮
        LED1 = 0; delay_ms(200);
        LED1 = 1; LED2 = 0; delay_ms(200);
        LED2 = 1; LED3 = 0; delay_ms(200);
        LED3 = 1; LED4 = 0; delay_ms(200);
        LED4 = 1; LED5 = 0; delay_ms(200);
        LED5 = 1; LED6 = 0; delay_ms(200);
        LED6 = 1; LED7 = 0; delay_ms(200);
        LED7 = 1; LED8 = 0; delay_ms(200);
        LED8 = 1; delay_ms(200);
    }
}
```

> [!note] 代码解读
> - `LED1 = 0;` → 第1个LED亮
> - `LED1 = 1; LED2 = 0;` → 第1个灭，第2个亮
> - `delay_ms(200);` → 保持200ms
> - 依次类推，形成"流水"效果

### 3.3 方法二：整端口赋值法（更简洁）

```c
#include <reg51.h>

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    while(1) {
        P1 = 0xFE;  delay_ms(200);  // 1111 1110 → LED1亮
        P1 = 0xFD;  delay_ms(200);  // 1111 1101 → LED2亮
        P1 = 0xFB;  delay_ms(200);  // 1111 1011 → LED3亮
        P1 = 0xF7;  delay_ms(200);  // 1111 0111 → LED4亮
        P1 = 0xEF;  delay_ms(200);  // 1110 1111 → LED5亮
        P1 = 0xDF;  delay_ms(200);  // 1101 1111 → LED6亮
        P1 = 0xBF;  delay_ms(200);  // 1011 1111 → LED7亮
        P1 = 0x7F;  delay_ms(200);  // 0111 1111 → LED8亮
    }
}
```

> [!tip] 怎么看这些十六进制数？
> ```
> P1 = 0xFE = 1111 1110
>              ↑
>              这位是0 → 对应的LED亮（低电平驱动）
> 其余位是1 → 对应的LED灭
>
> 0xFE → 1111 1110 → LED1亮
> 0xFD → 1111 1101 → LED2亮
> 0xFB → 1111 1011 → LED3亮
> 0xF7 → 1111 0111 → LED4亮
> 0xEF → 1110 1111 → LED5亮
> 0xDF → 1101 1111 → LED6亮
> 0xBF → 1011 1111 → LED7亮
> 0x7F → 0111 1111 → LED8亮
> ```

### 3.4 方法三：移位法（最优雅 ⭐推荐）

```c
#include <reg51.h>
#include <intrins.h>    // 需要用到循环移位函数

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    unsigned char led = 0xFE;   // 初始：1111 1110

    while(1) {
        P1 = led;               // 输出到P1口
        delay_ms(200);
        led = _crol_(led, 1);   // 循环左移1位
    }
}
```

> [!tip] `_crol_` 是什么？
> `_crol_(value, n)` = 把 value 循环左移 n 位。
> 最高位不会丢失，而是"绕"回到最低位。
> ```
> 0xFE = 1111 1110
> _crol_(0xFE, 1) = 1111 1101 = 0xFD  ← 左移1位，最高位的1绕回来了
> _crol_(0xFD, 1) = 1111 1011 = 0xFB
> ...一直到...
> _crol_(0x7F, 1) = 1111 1110 = 0xFE  ← 绕回来了！自动循环
> ```
> 同理 `_cror_(value, n)` = 循环右移。

### 3.5 方法四：数组法（适合复杂花样）

```c
#include <reg51.h>

// 把所有花样存在数组里（放ROM不占RAM）
unsigned char code patterns[] = {
    0xFE, 0xFD, 0xFB, 0xF7,   // 单灯左移
    0xEF, 0xDF, 0xBF, 0x7F,
    0x7F, 0xBF, 0xDF, 0xEF,   // 单灯右移
    0xF7, 0xFB, 0xFD, 0xFE,
    0x00,                       // 全亮
    0xFF,                       // 全灭
    0xAA, 0x55,                 // 交替闪烁
    0xAA, 0x55,
};

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    unsigned char i;
    while(1) {
        for (i = 0; i < sizeof(patterns); i++) {
            P1 = patterns[i];
            delay_ms(200);
        }
    }
}
```

### 3.6 八路流水灯效果大全

```c
#include <reg51.h>
#include <intrins.h>

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

// 效果1：单灯左移
void effect_left() {
    unsigned char led = 0xFE;
    unsigned char i;
    for (i = 0; i < 8; i++) {
        P1 = led;
        delay_ms(150);
        led = _crol_(led, 1);
    }
}

// 效果2：单灯右移
void effect_right() {
    unsigned char led = 0x7F;
    unsigned char i;
    for (i = 0; i < 8; i++) {
        P1 = led;
        delay_ms(150);
        led = _cror_(led, 1);
    }
}

// 效果3：两端向中间汇聚
void effect_gather() {
    unsigned char i;
    unsigned char left = 0xFE;
    unsigned char right = 0x7F;
    for (i = 0; i < 4; i++) {
        P1 = left & right;     // 两个掩码取与
        delay_ms(300);
        left = _crol_(left, 1);
        right = _cror_(right, 1);
    }
}

// 效果4：从中间向两端散开
void effect_spread() {
    unsigned char i;
    unsigned char left = 0xEF;
    unsigned char right = 0xF7;
    for (i = 0; i < 4; i++) {
        P1 = left & right;
        delay_ms(300);
        left = _crol_(left, 1);
        right = _cror_(right, 1);
    }
}

// 效果5：逐个点亮（累加）
void effect_accumulate() {
    unsigned char led = 0xFF;
    unsigned char i;
    for (i = 0; i < 8; i++) {
        led = led << 1;        // 左移一位
        P1 = led;
        delay_ms(300);
    }
}

// 效果6：奇偶交替闪烁
void effect_alternate() {
    P1 = 0xAA;   // 1010 1010
    delay_ms(300);
    P1 = 0x55;   // 0101 0101
    delay_ms(300);
    P1 = 0xAA;
    delay_ms(300);
    P1 = 0x55;
    delay_ms(300);
}

// 效果7：呼吸灯效果（渐亮渐灭）
void effect_breath() {
    unsigned char i, j;
    // 渐亮
    for (i = 0; i < 5; i++) {
        P1 = 0x00;  delay_ms(50);
        P1 = 0xFF;  delay_ms(50);
    }
    // 渐灭
    for (i = 0; i < 5; i++) {
        P1 = 0xFF;  delay_ms(100);
        P1 = 0x00;  delay_ms(100);
    }
}

void main() {
    while(1) {
        effect_left();         // 单灯左移
        effect_right();        // 单灯右移
        effect_gather();       // 两端汇聚
        effect_spread();       // 中间散开
        effect_accumulate();   // 逐个点亮
        effect_alternate();    // 奇偶闪烁
        effect_breath();       // 呼吸灯
    }
}
```

---

## 四、按键输入

### 4.1 独立按键（带消抖）

```c
#include <reg51.h>

sbit LED  = P1^0;
sbit KEY  = P3^2;      // 按键接P3.2

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    LED = 1;            // 初始灭
    while(1) {
        if (KEY == 0) {            // 检测按键按下
            delay_ms(10);          // 消抖延时10ms
            if (KEY == 0) {        // 再次确认
                LED = ~LED;        // LED翻转
                while(KEY == 0);   // 等待按键松开
            }
        }
    }
}
```

> [!tip] 按键消抖三步法
> 1. **检测到按下** → `if (KEY == 0)`
> 2. **延时消抖** → `delay_ms(10)`（机械按键抖动5~20ms）
> 3. **再次确认** → `if (KEY == 0)`（真的按下了才执行）
> 4. **等待松开** → `while(KEY == 0)`（防止一直按住触发多次）

### 4.2 矩阵键盘扫描（4×4）

```c
#include <reg51.h>

#define KEY_PORT P1

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

// 返回键值0~15，无按键返回0xFF
unsigned char key_scan() {
    unsigned char i, j, key = 0xFF;

    for (i = 0; i < 4; i++) {
        KEY_PORT = ~(0x01 << i);       // 第i行输出低电平

        if ((KEY_PORT & 0xF0) != 0xF0) {  // 检测哪列被按下
            delay_ms(10);               // 消抖
            if ((KEY_PORT & 0xF0) != 0xF0) {
                unsigned char temp = KEY_PORT & 0xF0;
                switch(temp) {
                    case 0xE0: key = i*4+0; break;
                    case 0xD0: key = i*4+1; break;
                    case 0xB0: key = i*4+2; break;
                    case 0x70: key = i*4+3; break;
                }
                while((KEY_PORT & 0xF0) != 0xF0); // 等待松开
                return key;
            }
        }
    }
    return 0xFF;
}

void main() {
    unsigned char key;
    while(1) {
        key = key_scan();
        if (key != 0xFF) {
            P2 = key;    // 把键值显示到P2口
        }
    }
}
```

---

## 五、蜂鸣器与继电器

### 5.1 有源蜂鸣器（给电就响）

```c
#include <reg51.h>

sbit BEEP = P1^5;

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    while(1) {
        BEEP = 0;         // 响
        delay_ms(500);
        BEEP = 1;         // 停
        delay_ms(1000);
    }
}
```

### 5.2 继电器控制

```c
#include <reg51.h>

sbit RELAY = P2^0;

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    RELAY = 1;          // 初始断开
    while(1) {
        RELAY = 0;      // 吸合
        delay_ms(2000);
        RELAY = 1;      // 断开
        delay_ms(2000);
    }
}
```

> [!warning] 驱动注意
> 蜂鸣器和继电器都需要较大电流，==不能直接用单片机引脚驱动==，需要通过三极管（如S8050）或ULN2003驱动。

---

## 🔗 相关笔记

- [[C51语法速查总览]] — 返回总览
- [[C51-SFR与寄存器声明]] — sbit语法详解
- [[C51-中断函数语法]] — 用中断检测按键
- [[51单片机GPIO编程]] — 更多GPIO案例
