---
title: 51单片机GPIO编程
date: 2026-04-21
tags:
  - 51单片机
  - GPIO
  - LED
  - 蜂鸣器
  - 继电器
aliases:
  - 8051 GPIO
  - IO口编程
---

# 51单片机GPIO编程

> [!info] 前置知识
> 本笔记详解51单片机I/O端口的编程方法。需先了解 [[51单片机硬件架构]] 和 [[C51编程基础]]。返回 [[51单片机知识总览]]

## I/O端口工作模式

> [!important] 四种工作模式
> 51单片机的I/O端口有4种工作模式，但==P1、P2、P3口默认为准双向模式==。

### 端口模式对比

| 模式 | 说明 | 适用端口 | 特点 |
|------|------|----------|------|
| 准双向（弱上拉） | 默认模式，可读可写 | P1、P2、P3 | 输出1时驱动能力弱 |
| 推挽输出 | 强高低驱动 | 需外接上拉 | 驱动能力强 |
| 开漏输出 | 输出0有效，需外接上拉 | P0默认 | 可实现线与 |
| 高阻输入 | 浮空输入 | — | 51不直接支持 |

### P0口特殊说明

> [!warning] P0口是开漏输出
> P0口==内部没有上拉电阻==，作为I/O使用时==必须外接上拉电阻==（通常10KΩ）。
> P0口在访问外部存储器时复用为地址/数据总线。

```c
// P0口使用示例（需外接上拉电阻）
#include <reg51.h>
sbit LED = P0^0;

void main() {
    LED = 0;  // LED亮（低电平驱动，灌电流）
    LED = 1;  // LED灭（高电平，靠上拉电阻）
}
```

## GPIO基本操作

### 整端口操作

```c
#include <reg51.h>

void main() {
    // 输出操作
    P1 = 0x00;   // P1全部输出低电平（8个LED全亮）
    P1 = 0xFF;   // P1全部输出高电平（8个LED全灭）
    P1 = 0x55;   // 0101 0101，奇数位亮
    P1 = 0xAA;   // 1010 1010，偶数位亮

    // 读取操作（先输出1再读）
    P1 = 0xFF;   // 先写1（准双向口要求）
    unsigned char val = P1;  // 读取P1口状态
}
```

### 单引脚操作（sbit）

```c
#include <reg51.h>

// sbit定义
sbit LED1 = P1^0;   // P1.0
sbit LED2 = P1^1;   // P1.1
sbit BEEP = P1^5;   // P1.5 蜂鸣器
sbit RELAY = P2^0;  // P2.0 继电器

void main() {
    LED1 = 0;       // P1.0输出低电平
    LED1 = 1;       // P1.0输出高电平
    LED1 = ~LED1;   // P1.0取反

    // 位操作宏
    P1 |= 0x01;     // P1.0置1（不影响其他位）
    P1 &= ~0x01;    // P1.0清0（不影响其他位）
    P1 ^= 0x01;     // P1.0取反（不影响其他位）
}
```

> [!tip] 读取引脚状态
> 准双向口读取前==必须先输出高电平==，否则读到的可能是之前输出的值。
> ```c
> // 正确的读取方式
> P1 = 0xFF;        // 先全部置1
> if (P1 & 0x01) {  // 再读取P1.0
>     // P1.0为高电平
> }
> ```

## LED控制

### LED闪烁（延时函数版）

```c
#include <reg51.h>

#define LED P1

// 软件延时（12MHz晶振，约1ms）
void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    while (1) {
        LED = 0x00;       // 全亮
        delay_ms(500);    // 延时500ms
        LED = 0xFF;       // 全灭
        delay_ms(500);
    }
}
```

### LED流水灯

```c
#include <reg51.h>
#include <intrins.h>

#define LED P1

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    unsigned char led = 0xFE;  // 1111 1110，第一个LED亮

    while (1) {
        LED = led;
        delay_ms(300);
        led = _crol_(led, 1);  // 循环左移1位
    }
}
```

### 多种流水灯效果

```c
#include <reg51.h>
#include <intrins.h>

#define LED P1

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

// 效果1：单个LED依次点亮
void mode1() {
    unsigned char i;
    unsigned char led = 0xFE;
    for (i = 0; i < 8; i++) {
        LED = led;
        delay_ms(200);
        led = _crol_(led, 1);
    }
}

// 效果2：LED从两端向中间
void mode2() {
    unsigned char i;
    unsigned char led = 0x7E;  // 0111 1110
    for (i = 0; i < 4; i++) {
        LED = led;
        delay_ms(300);
        led = (led << 1) | (led >> 7);
        led |= 0x81;  // 保持两端
        // 简化：直接设置
    }
}

// 效果3：LED全部闪烁
void mode3() {
    LED = 0x00;
    delay_ms(500);
    LED = 0xFF;
    delay_ms(500);
}

// 效果4：奇偶交替闪烁
void mode4() {
    LED = 0x55;  // 0101 0101
    delay_ms(500);
    LED = 0xAA;  // 1010 1010
    delay_ms(500);
}

void main() {
    while (1) {
        mode1();
        mode3();
        mode4();
    }
}
```

## 蜂鸣器控制

### 有源蜂鸣器（直流驱动）

```c
#include <reg51.h>

sbit BEEP = P1^5;

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    while (1) {
        BEEP = 0;         // 蜂鸣器响（低电平驱动）
        delay_ms(500);
        BEEP = 1;         // 蜂鸣器关
        delay_ms(1000);
    }
}
```

### 无源蜂鸣器（PWM驱动）

```c
#include <reg51.h>

sbit BEEP = P1^5;

// 产生方波驱动无源蜂鸣器
void beep(unsigned int freq, unsigned int duration) {
    // freq: 频率(Hz), duration: 持续时间(ms)
    unsigned int i;
    unsigned int half_period;
    unsigned int j;

    // 半周期 = 500000 / freq (μs)
    half_period = 500000 / freq;

    for (i = 0; i < duration; i++) {
        BEEP = ~BEEP;
        // 粗略延时
        for (j = half_period; j > 0; j--);
    }
    BEEP = 1;  // 关闭
}

void main() {
    while (1) {
        beep(1000, 500);  // 1kHz，响500ms
        delay_ms(1000);
    }
}
```

> [!tip] 蜂鸣器类型
> - ==有源蜂鸣器==：内部有振荡电路，给直流电就响，控制简单
> - ==无源蜂鸣器==：需要方波驱动，频率决定音调，可演奏音乐

## 继电器控制

```c
#include <reg51.h>

sbit RELAY = P2^0;

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    RELAY = 1;  // 继电器默认断开（高电平）

    while (1) {
        RELAY = 0;         // 继电器吸合
        delay_ms(2000);    // 保持2秒
        RELAY = 1;         // 继电器断开
        delay_ms(2000);
    }
}
```

> [!warning] 继电器驱动
> 继电器需要较大驱动电流，通常通过==三极管==或==光耦==驱动，不能直接用单片机I/O驱动。

## 按键输入

### 独立按键

```c
#include <reg51.h>

sbit KEY1 = P3^0;
sbit KEY2 = P3^1;
sbit LED  = P1^0;

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    LED = 1;  // LED初始灭

    while (1) {
        if (KEY1 == 0) {          // 检测按键按下（低电平有效）
            delay_ms(10);         // 消抖延时
            if (KEY1 == 0) {      // 再次确认
                LED = ~LED;       // LED状态翻转
                while (!KEY1);    // 等待按键释放
            }
        }
    }
}
```

> [!important] 按键消抖
> 机械按键在按下和释放时有==5~20ms的抖动==，必须通过软件延时消抖：
> 1. 检测到按键按下
> 2. 延时10~20ms
> 3. 再次检测确认
> 4. 执行按键动作
> 5. 等待按键释放

### 矩阵键盘

```c
#include <reg51.h>

#define KEY_PORT P1

// 延时函数
void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

// 矩阵键盘扫描（4×4）
// 返回0~15的键值，无按键返回-1(0xFF)
unsigned char KeyScan() {
    unsigned char key = 0xFF;
    unsigned char i, j;

    // 4行扫描
    for (i = 0; i < 4; i++) {
        KEY_PORT = ~(0x01 << i);  // 第i行输出低电平

        // 读取4列
        if ((KEY_PORT & 0xF0) != 0xF0) {
            delay_ms(10);  // 消抖
            if ((KEY_PORT & 0xF0) != 0xF0) {
                // 确认有按键
                unsigned char temp = KEY_PORT & 0xF0;
                switch (temp) {
                    case 0xE0: key = i * 4 + 0; break;  // 第0列
                    case 0xD0: key = i * 4 + 1; break;  // 第1列
                    case 0xB0: key = i * 4 + 2; break;  // 第2列
                    case 0x70: key = i * 4 + 3; break;  // 第3列
                }
                while ((KEY_PORT & 0xF0) != 0xF0);  // 等待释放
                return key;
            }
        }
    }
    return key;
}

void main() {
    unsigned char key;
    while (1) {
        key = KeyScan();
        if (key != 0xFF) {
            // 处理按键
            P2 = key;  // 将键值显示到P2口
        }
    }
}
```

## 相关笔记

- [[51单片机知识总览]] — 返回总览
- [[51单片机硬件架构]] — I/O端口硬件结构
- [[C51编程基础]] — sbit、sfr语法
- [[51单片机常用外设编程]] — 更多外设驱动
