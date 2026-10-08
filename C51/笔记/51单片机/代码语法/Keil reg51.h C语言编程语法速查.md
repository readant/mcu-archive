---
title: Keil reg51.h C语言编程语法速查
date: 2026-04-22
tags:
  - 51单片机
  - C51
  - reg51
  - 语法
  - 速查手册
aliases:
  - C51语法手册
  - Keil C51 Reference
  - reg51.h 语法
cssclasses:
  - wide-page
---

# Keil `<reg51.h>` C语言编程语法速查

> [!abstract] 本笔记定位
> 系统总结 Keil C51 中与 `<reg51.h>` 密切相关的全部 C 语言扩展语法，涵盖 SFR 定义、存储区域、位操作、中断函数、编译控制、内置函数等，可作为日常编程的==完整语法速查手册==。

---

## 一、`<reg51.h>` 头文件内容全解

> [!note] reg51.h 是什么
> `reg51.h` 是 Keil C51 编译器提供的==标准头文件==，里面用 `sfr` 关键字声明了 AT89C51 所有21个特殊功能寄存器（SFR）的地址映射。`#include <reg51.h>` 是每个 51 单片机 C 程序的起点。

### 1.1 完整 SFR 声明

```c
/*  BYTE Register  */
sfr P0    = 0x80;   // P0 口
sfr P1    = 0x90;   // P1 口
sfr P2    = 0xA0;   // P2 口
sfr P3    = 0xB0;   // P3 口
sfr PSW   = 0xD0;   // 程序状态字
sfr ACC   = 0xE0;   // 累加器
sfr B     = 0xF0;   // B 寄存器
sfr SP    = 0x81;   // 堆栈指针
sfr DPL   = 0x82;   // 数据指针低字节
sfr DPH   = 0x83;   // 数据指针高字节
sfr PCON  = 0x87;   // 电源控制寄存器
sfr TCON  = 0x88;   // 定时器/计数器控制寄存器
sfr TMOD  = 0x89;   // 定时器/计数器模式控制寄存器
sfr TL0   = 0x8A;   // 定时器0 低字节
sfr TL1   = 0x8B;   // 定时器1 低字节
sfr TH0   = 0x8C;   // 定时器0 高字节
sfr TH1   = 0x8D;   // 定时器1 高字节
sfr SCON  = 0x98;   // 串口控制寄存器
sfr SBUF  = 0x99;   // 串口数据缓冲寄存器
sfr IE    = 0xA8;   // 中断允许寄存器
sfr IP    = 0xB8;   // 中断优先级控制寄存器
```

### 1.2 SFR 位声明（sbit）

`reg51.h` 中同样用 `sbit` 声明了所有==可位寻址==的 SFR 位：

```c
/*  PSW  (D0H)  */
sbit CY    = PSW^7;   // 进位标志
sbit AC    = PSW^6;   // 辅助进位标志
sbit F0    = PSW^5;   // 用户标志0
sbit RS1   = PSW^4;   // 寄存器组选择位1
sbit RS0   = PSW^3;   // 寄存器组选择位0
sbit OV    = PSW^2;   // 溢出标志
sbit UD    = PSW^1;   // 保留位
sbit P     = PSW^0;   // 奇偶校验位

/*  TCON  (88H)  */
sbit TF1   = TCON^7;  // 定时器1溢出中断请求标志
sbit TR1   = TCON^6;  // 定时器1运行控制位
sbit TF0   = TCON^5;  // 定时器0溢出中断请求标志
sbit TR0   = TCON^4;  // 定时器0运行控制位
sbit IE1   = TCON^3;  // 外部中断1请求标志
sbit IT1   = TCON^2;  // 外部中断1触发方式选择
sbit IE0   = TCON^1;  // 外部中断0请求标志
sbit IT0   = TCON^0;  // 外部中断0触发方式选择

/*  IE   (A8H)  */
sbit EA    = IE^7;    // CPU总中断允许控制位
sbit ES    = IE^4;    // 串行口中断允许位
sbit ET1   = IE^3;    // 定时/计数器1(T1)中断允许位
sbit EX1   = IE^2;    // 外部中断1中断允许位
sbit ET0   = IE^1;    // 定时/计数器0(T0)中断允许位
sbit EX0   = IE^0;    // 外部中断0中断允许位

/*  IP   (B8H)  */
sbit PS    = IP^4;    // 串行口中断优先级控制位
sbit PT1   = IP^3;    // 定时/计数器1(T1)中断优先级控制位
sbit PX1   = IP^2;    // 外部中断1中断优先级控制位
sbit PT0   = IP^1;    // 定时/计数器0(T0)中断优先级控制位
sbit PX0   = IP^0;    // 外部中断0中断优先级控制位

/*  P3   (B0H) — 第二功能位  */
sbit RD    = P3^7;    // 外部数据存储器读选通
sbit WR    = P3^6;    // 外部数据存储器写选通
sbit T1    = P3^5;    // 定时/计数器1外部计数输入
sbit T0    = P3^4;    // 定时/计数器0外部计数输入
sbit INT1  = P3^3;    // 外部中断1输入
sbit INT0  = P3^2;    // 外部中断0输入
sbit TXD   = P3^1;    // 串行口发送
sbit RXD   = P3^0;    // 串行口接收

/*  SCON  (98H)  */
sbit SM0   = SCON^7;  // 串口工作方式选择位0
sbit SM1   = SCON^6;  // 串口工作方式选择位1
sbit SM2   = SCON^5;  // 多机通信控制位
sbit REN   = SCON^4;  // 允许/禁止串行接收控制位
sbit TB8   = SCON^3;  // 发送数据第9位
sbit RB8   = SCON^2;  // 接收数据第9位
sbit TI    = SCON^1;  // 发送中断标志位
sbit RI    = SCON^0;  // 接收中断标志位

/*  P0, P1, P2, P3 端口位  */
sbit P0_0 = P0^0;  sbit P0_1 = P0^1;  sbit P0_2 = P0^2;  sbit P0_3 = P0^3;
sbit P0_4 = P0^4;  sbit P0_5 = P0^5;  sbit P0_6 = P0^6;  sbit P0_7 = P0^7;
sbit P1_0 = P1^0;  sbit P1_1 = P1^1;  sbit P1_2 = P1^2;  sbit P1_3 = P1^3;
sbit P1_4 = P1^4;  sbit P1_5 = P1^5;  sbit P1_6 = P1^6;  sbit P1_7 = P1^7;
sbit P2_0 = P2^0;  sbit P2_1 = P2^1;  sbit P2_2 = P2^2;  sbit P2_3 = P2^3;
sbit P2_4 = P2^4;  sbit P2_5 = P2^5;  sbit P2_6 = P2^6;  sbit P2_7 = P2^7;
sbit P3_0 = P3^0;  sbit P3_1 = P3^1;  sbit P3_2 = P3^2;  sbit P3_3 = P3^3;
sbit P3_4 = P3^4;  sbit P3_5 = P3^5;  sbit P3_6 = P3^6;  sbit P3_7 = P3^7;
```

> [!tip] reg51.h vs reg52.h
> - `reg51.h`：AT89C51（无T2），21个SFR
> - `reg52.h`：AT89C52（有T2），多出 `T2CON`、`T2MOD`、`RCAP2L`、`RCAP2H`、`TL2`、`TH2` 共6个SFR

---

## 二、C51 扩展关键字

> [!important] C51 vs 标准 C
> C51 在 ANSI C 基础上新增了以下关键字，用于直接操作 8051 硬件资源。

### 2.1 关键字总览

| 关键字 | 用途 | 示例 |
|--------|------|------|
| `sfr` | 声明8位SFR | `sfr P1 = 0x90;` |
| `sfr16` | 声明16位SFR | `sfr16 T2 = 0xCC;` |
| `sbit` | 声明SFR中的位 | `sbit LED = P1^0;` |
| `bit` | 声明位变量 | `bit flag = 0;` |
| `data` | 内部RAM直接寻址 | `unsigned char data var;` |
| `idata` | 内部RAM间接寻址 | `unsigned char idata var;` |
| `pdata` | 外部RAM分页寻址 | `unsigned char pdata var;` |
| `xdata` | 外部RAM间接寻址 | `unsigned int xdata var;` |
| `code` | ROM常量存储 | `unsigned char code table[] = {...};` |
| `bdata` | 可位寻址的内部RAM | `unsigned char bdata flags;` |
| `interrupt` | 中断服务函数 | `void func() interrupt 1` |
| `using` | 指定工作寄存器组 | `void func() interrupt 1 using 1` |
| `reentrant` | 可重入函数 | `int func(int a) reentrant` |
| `volatile` | 禁止编译器优化 | `volatile unsigned char count;` |
| `at` | 绝对地址定位 | `unsigned char xdata buf[100] _at_ 0x1000;` |
| `alien` | PL/M-51接口 | `alien int plm_func(void);` |
| `small` | 小存储模式 | 编译选项或 `#pragma` |
| `compact` | 紧凑存储模式 | 编译选项或 `#pragma` |
| `large` | 大存储模式 | 编译选项或 `#pragma` |
| `sbit16` | 16位SFR位声明 | `sbit16 T2EX = T2CON^1;`（仅部分编译器） |

### 2.2 `sfr` / `sfr16` — 特殊功能寄存器声明

```c
// 语法
sfr  寄存器名 = 地址常量;    // 8位，地址范围 0x80~0xFF
sfr16 寄存器名 = 地址常量;   // 16位，地址为低字节地址

// 示例
sfr  P0   = 0x80;     // P0口，8位
sfr  P1   = 0x90;     // P1口，8位
sfr16 DPTR = 0x82;    // 数据指针，16位（低字节0x82，高字节0x83）
sfr16 T2   = 0xCC;    // 定时器2，16位（仅reg52.h）

// 使用——直接赋值即操作硬件寄存器
P1 = 0xFF;            // P1口全部输出高电平
P1 = P1 | 0x01;       // P1.0置1
P1 = P1 & ~0x01;      // P1.0清0
```

> [!warning] sfr 规则
> - 地址必须是==整型常量==，范围 `0x80~0xFF`
> - `sfr` 声明==必须在函数外部==（全局作用域）
> - 不能用 `sfr` 声明数组或指针
> - `sfr16` 的地址是==低字节地址==，高字节自动+1

### 2.3 `sbit` — SFR位声明

```c
// 三种声明方式：

// 方式一：已声明的sfr名 ^ 位号（最常用）
sbit LED  = P1^0;      // P1口的第0位
sbit KEY  = P3^2;      // P3口的第2位
sbit RXD  = P3^0;      // P3口的第0位

// 方式二：直接地址常量 ^ 位号
sbit FLAG = 0xD0^7;    // 地址D0H的第7位（即PSW.7 = CY）

// 方式三：直接位地址
sbit CY   = 0xD7;      // 位地址D7H（即PSW.7）

// 使用
LED = 0;               // 输出低电平
LED = 1;               // 输出高电平
LED = ~LED;            // 取反
if (KEY == 0) { ... }  // 读取引脚状态
```

> [!warning] sbit 规则
> - 位号范围 `0~7`
> - `sbit` 声明==必须在函数外部==
> - 只有地址==能被8整除==的SFR才支持位寻址（即地址末位为0或8）

### 2.4 `bit` — 位变量

```c
// 声明位变量
bit flag = 0;            // 初始值为0
bit key_pressed = 0;
bit timer_overflow;

// 位变量作为函数参数和返回值
bit check_status(void) {
    if (P1 & 0x01) return 1;
    return 0;
}

void process(bit enable) {
    if (enable) {
        // ...
    }
}

// 位变量限制
// ✅ 可以：全局变量、局部变量、函数参数、返回值
// ❌ 不可以：数组、指针、强制类型转换
```

> [!tip] sbit vs bit 区别
> | 特性 | `sbit` | `bit` |
> |------|--------|------|
> | 本质 | SFR中的位（固定硬件地址） | 普通位变量（编译器分配） |
> | 地址 | 80H~FFH范围 | 20H~2FH的位寻址区 |
> | 初始化 | 必须在声明时指定 | 可在声明时或运行时赋值 |
> | 数量 | 最多128个（SFR位寻址区） | 最多128个（用户可用约16个） |

---

## 三、存储区域关键字

> [!important] 8051 存储器架构
> 8051 采用哈佛架构，程序存储器（ROM）和数据存储器（RAM）独立编址。C51 允许通过关键字==精确指定变量存放位置==。

### 3.1 存储区域对照表

| 关键字 | 存储区域 | 地址范围 | 寻址方式 | 速度 | 容量 | 说明 |
|--------|----------|----------|----------|------|------|------|
| `data` | 内部RAM低128B | `00H~7FH` | 直接寻址 | ==最快== | 128B | 默认存储区 |
| `idata` | 内部RAM全部256B | `00H~FFH` | 间接寻址 | 快 | 256B | 含高128B（与SFR地址重叠但物理独立） |
| `bdata` | 内部RAM位寻址区 | `20H~2FH` | 位+字节 | 快 | 16B | 可用sbit声明位变量 |
| `pdata` | 外部RAM分页 | `00H~FFH` | MOVX @Ri | 较慢 | 256B/页 | 分页访问 |
| `xdata` | 外部RAM | `0000H~FFFFH` | MOVX @DPTR | ==最慢== | 64KB | 常用于扩展RAM |
| `code` | 程序存储器ROM | `0000H~FFFFH` | MOVC | — | 64KB | 只读，存放常量表 |

### 3.2 存储区域使用示例

```c
// ========== data：最快，但容量小（128B），优先使用 ==========
unsigned char data  led_buf[8];     // LED缓冲区
unsigned char data  sys_status;     // 系统状态变量
unsigned int  data  counter;        // 计数器

// ========== idata：可访问全部256B内部RAM ==========
unsigned char idata uart_rx_buf[64]; // 串口接收缓冲
unsigned char idata temp_buf[32];    // 临时缓冲

// ========== bdata：可位寻址 ==========
unsigned char bdata ctrl_flags;     // 控制标志字节
sbit motor_on  = ctrl_flags^0;      // 电机开关
sbit alarm_en  = ctrl_flags^1;      // 报警使能
sbit data_rdy  = ctrl_flags^2;      // 数据就绪

// ========== xdata：外部RAM（64KB），速度慢 ==========
unsigned char xdata adc_buf[256];   // ADC采样缓冲
unsigned int  xdata wave_data[512]; // 波形数据
unsigned char xdata lcd_framebuf[128]; // LCD帧缓冲

// ========== code：ROM常量，不占用RAM ==========
unsigned char code seg_table[] = {   // 数码管段码表
    0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07,
    0x7F, 0x6F, 0x77, 0x7C, 0x39, 0x5E, 0x79, 0x71
};
unsigned char code *code str_table[] = { // 字符串指针表
    "OFF", "ON", "RUN", "STOP", "ERROR"
};

// ========== pdata：外部RAM分页访问 ==========
unsigned char pdata page_buf[200];
```

### 3.3 存储模型（Memory Model）

```c
// 通过编译选项或 #pragma 设置默认存储区域

// 小模式（默认）：所有变量默认放 data
#pragma small
// 未指定存储区域的变量 → data（内部RAM）

// 紧凑模式：默认放 pdata
#pragma compact
// 未指定存储区域的变量 → pdata（外部RAM分页）

// 大模式：默认放 xdata
#pragma large
// 未指定存储区域的变量 → xdata（外部RAM）

// 示例
#pragma small
unsigned char a;    // 等价于 unsigned char data a;
unsigned char xdata b;  // 显式指定为xdata
```

> [!tip] 存储模型选择建议
> - ==small 模式==：代码最小、速度最快，但RAM紧张
> - ==large 模式==：RAM充裕但速度慢、代码大
> - 推荐：使用 `small` 模式，大数组显式声明为 `xdata`

---

## 四、数据类型

### 4.1 C51 完整数据类型

| 数据类型 | 位数 | 字节数 | 值范围 | 说明 |
|----------|------|--------|--------|------|
| `bit` | 1 | — | 0 或 1 | C51特有，位变量 |
| `sbit` | 1 | — | 0 或 1 | C51特有，SFR位 |
| `sfr` | 8 | 1 | 0~255 | C51特有，SFR声明 |
| `sfr16` | 16 | 2 | 0~65535 | C51特有，16位SFR |
| `signed char` | 8 | 1 | -128~127 | |
| `unsigned char` | 8 | 1 | ==0~255== | ==最常用== |
| `signed int` | 16 | 2 | -32768~32767 | |
| `unsigned int` | 16 | 2 | 0~65535 | |
| `signed long` | 32 | 4 | $-2^{31}$~$2^{31}-1$ | |
| `unsigned long` | 32 | 4 | 0~4294967295 | |
| `float` | 32 | 4 | $\pm 1.175e{-}38$~$\pm 3.40e{+}38$ | ==尽量少用== |
| `double` | 32 | 4 | 同float | 51上double=float |
| 指针 | 16/24 | 2~3 | — | 通用指针3字节，存储指针2字节 |

> [!warning] 数据类型选择原则
> 1. ==优先 `unsigned char`==：最省RAM和ROM
> 2. 能用 `char` 就不用 `int`，能用 `int` 就不用 `long`
> 3. ==避免 `float`/`double`==：8051无硬件浮点单元，运算极慢
> 4. 需要小数时用==整数放大==代替（如 `value * 10` 代替 `value * 1.0`）

### 4.2 指针类型

```c
// 通用指针（3字节：1字节存储类型 + 2字节地址）
unsigned char *p;           // 可指向任何存储区域
p = &data_var;              // 指向data区
p = &xdata_var;             // 指向xdata区

// 存储特定指针（2字节：仅地址，速度快）
unsigned char data  *p1;    // 只能指向data区
unsigned char xdata *p2;    // 只能指向xdata区
unsigned char code  *p3;    // 只能指向code区

// 函数指针
void (*func_ptr)(void);     // 指向无参无返回值函数
```

> [!tip] 指针选择
> - 存储特定指针==更快更省==（2字节 vs 3字节）
> - 明确知道目标存储区域时，优先使用存储特定指针

---

## 五、中断函数语法

### 5.1 中断号与中断源

| 中断号 | 中断源 | 入口地址 | 触发条件 | 寄存器标志 |
|--------|--------|----------|----------|-----------|
| `0` | 外部中断0 (INT0) | `0003H` | P3.2 低电平/下降沿 | IE0 |
| `1` | 定时器0溢出 (T0) | `000BH` | T0计数溢出 | TF0 |
| `2` | 外部中断1 (INT1) | `0013H` | P3.3 低电平/下降沿 | IE1 |
| `3` | 定时器1溢出 (T1) | `001BH` | T1计数溢出 | TF1 |
| `4` | 串口中断 (RI/TI) | `0023H` | 接收完成/发送完成 | RI + TI |

### 5.2 中断函数语法格式

```c
// 完整格式
void 函数名() interrupt 中断号 [using 寄存器组] [reentrant]
{
    // 中断服务代码
}

// ========== 基本示例 ==========

// 外部中断0
void INT0_ISR() interrupt 0 {
    // P3.2 触发
}

// 定时器0中断
void Timer0_ISR() interrupt 1 {
    TH0 = 0x3C;    // 重装初值
    TL0 = 0xB0;
}

// 外部中断1
void INT1_ISR() interrupt 2 {
    // P3.3 触发
}

// 定时器1中断
void Timer1_ISR() interrupt 3 {
    TH1 = 0xDC;
    TL1 = 0x00;
}

// 串口中断
void UART_ISR() interrupt 4 {
    if (RI) {
        RI = 0;
        unsigned char dat = SBUF;  // 读取接收数据
    }
    if (TI) {
        TI = 0;
        // 发送完成处理
    }
}
```

### 5.3 `using` 关键字 — 寄存器组切换

```c
// using 0~3，指定中断使用的寄存器组
// 避免中断与主程序的工作寄存器冲突

void Timer0_ISR() interrupt 1 using 1 {
    // 此中断使用第1组工作寄存器 (R0~R7 → 08H~0FH)
    // 主程序可能使用第0组 (00H~07H)
    // 两者互不干扰
}

void UART_ISR() interrupt 4 using 2 {
    // 此中断使用第2组工作寄存器 (R0~R7 → 10H~17H)
}

// 工作寄存器组与地址的对应关系：
// using 0 → 00H~07H（默认）
// using 1 → 08H~0FH
// using 2 → 10H~17H
// using 3 → 18H~1FH
```

### 5.4 `reentrant` 关键字 — 可重入函数

```c
// 普通C51函数默认不可重入（使用固定覆盖区）
// 如果中断中调用的函数也被主循环调用，需要 reentrant

int add(int a, int b) reentrant {
    return a + b;    // 可重入版本，使用堆栈传递参数
}

// 中断中调用
void Timer0_ISR() interrupt 1 {
    int result = add(1, 2);  // 安全
}

// 主循环中也调用
void main() {
    int result = add(3, 4);  // 安全，不会冲突
}
```

> [!danger] 中断函数铁律
> | 规则 | 说明 |
> |------|------|
> | ❌ 无返回值 | `void` only |
> | ❌ 无参数 | `void func() interrupt x` |
> | ❌ 不能被调用 | 中断函数不能被其他函数直接调用 |
> | ❌ 避免长代码 | 尽量短小，设标志位让主循环处理 |
> | ❌ 避免浮点运算 | 浮点库不可重入 |
> | ✅ 保护共享变量 | 用 `volatile` 或关中断 |

---

## 六、`volatile` 关键字

```c
// volatile 告诉编译器：此变量可能被"不可预见"的方式修改
// 编译器不会对该变量的读写进行优化（不会缓存到寄存器）

// 场景1：中断中修改的变量
volatile unsigned char timer_count = 0;

void Timer0_ISR() interrupt 1 {
    timer_count++;    // 中断中修改
}

void main() {
    while (timer_count < 100) {
        // 没有 volatile，编译器可能把 timer_count 缓存到寄存器
        // 导致永远读不到中断中更新的值
    }
}

// 场景2：内存映射的硬件寄存器（SFR本身已由编译器处理）
// 场景3：多线程/中断共享的标志位
volatile bit data_ready = 0;
volatile bit uart_busy = 0;
```

---

## 七、`_at_` 绝对地址定位

```c
// 将变量定位到指定的绝对地址

// 语法：类型 [存储区] 变量名 _at_ 地址;

unsigned char xdata lcd_buf[128] _at_ 0x1000;  // 外部RAM 1000H开始
unsigned char data  sys_flag _at_ 0x30;         // 内部RAM 30H
unsigned char code  version_str[] _at_ 0x100 = "V1.0"; // ROM 100H

// 常用场景：
// 1. 与硬件固定地址的RAM对应
// 2. 多个程序模块共享固定地址的数据
// 3. 将常量表放在ROM的指定位置
```

> [!warning] _at_ 限制
> - 绝对地址变量==不能初始化==
> - 不能用于函数内部的局部变量
> - 位变量（bit）不能用 `_at_`

---

## 八、内置函数（`intrins.h`）

> [!note] intrins.h
> Keil C51 提供的==编译器内置函数==，直接生成对应的8051机器指令，效率极高。

```c
#include <intrins.h>

// ========== 循环移位 ==========

unsigned char _crol_(unsigned char c, unsigned char b);
// 循环左移：将c循环左移b位
// 例：_crol_(0x01, 1) → 0x02
// 例：_crol_(0x80, 1) → 0x01（最高位移到最低位）

unsigned char _cror_(unsigned char c, unsigned char b);
// 循环右移：将c循环右移b位
// 例：_cror_(0x01, 1) → 0x80

unsigned int _irol_(unsigned int i, unsigned char b);
// 16位循环左移

unsigned int _iror_(unsigned int i, unsigned char b);
// 16位循环右移

unsigned long _lrol_(unsigned long l, unsigned char b);
// 32位循环左移

unsigned long _lror_(unsigned long l, unsigned char b);
// 32位循环右移

// ========== 空操作 ==========
void _nop_(void);
// 生成一条 NOP 指令，延时1个机器周期
// 常用于精确时序控制

// ========== 位测试 ==========
bit _testbit_(bit b);
// 测试位值并清零（对应8051的 JBC 指令）
// 返回b的原始值，然后将b清零
// 例：if (_testbit_(flag)) { ... }  // 原子操作：测试+清零
```

### 经典应用：LED流水灯

```c
#include <reg51.h>
#include <intrins.h>

void delay_ms(unsigned int ms) {
    unsigned int i, j;
    for (i = ms; i > 0; i--)
        for (j = 110; j > 0; j--);
}

void main() {
    unsigned char led = 0xFE;  // 1111 1110

    while (1) {
        P1 = led;
        delay_ms(300);
        led = _crol_(led, 1);  // 循环左移1位
        // 0xFE → 0xFD → 0xFB → 0xF7 → 0xEF → 0xDF → 0xBF → 0x7F → 0xFE
    }
}
```

---

## 九、预处理器与常用宏

### 9.1 类型重定义

```c
// 简化书写，提高可移植性
typedef unsigned char  uint8;
typedef unsigned int   uint16;
typedef unsigned long  uint32;
typedef signed char    int8;
typedef signed int     int16;
typedef signed long    int32;
typedef bit            bool;

// 使用
uint8  led_val = 0xFF;
uint16 adc_result = 0;
bool   flag = 0;
```

### 9.2 位操作宏

```c
// ========== 通用位操作宏 ==========
#define BIT_SET(var, bit)    ((var) |=  (1 << (bit)))   // 置1
#define BIT_CLR(var, bit)    ((var) &= ~(1 << (bit)))   // 清0
#define BIT_TOG(var, bit)    ((var) ^=  (1 << (bit)))   // 取反
#define BIT_GET(var, bit)    (((var) >> (bit)) & 0x01)  // 读取

// 使用示例
unsigned char port = 0x00;
BIT_SET(port, 3);     // port = 0x08
BIT_CLR(port, 3);     // port = 0x00
BIT_TOG(port, 0);     // port = 0x01
if (BIT_GET(port, 0)) { ... }

// ========== 字节位操作宏 ==========
#define BYTE_SET(var, mask)   ((var) |=  (mask))
#define BYTE_CLR(var, mask)   ((var) &= ~(mask))

// ========== 中断控制宏 ==========
#define ENABLE_ALL_IRQ()   (EA = 1)
#define DISABLE_ALL_IRQ()  (EA = 0)
#define ENABLE_IRQ(x)      (EA = 1, x = 1)
#define DISABLE_IRQ(x)     (x = 0)
```

### 9.3 条件编译

```c
// ========== 调试开关 ==========
#define DEBUG

#ifdef DEBUG
    #define DBG_LOG(msg)  UART_SendString(msg)
    #define DBG_VAL(v)    UART_SendInt(v)
#else
    #define DBG_LOG(msg)
    #define DBG_VAL(v)
#endif

// ========== 硬件版本选择 ==========
#define HW_VERSION_V2

#ifdef HW_VERSION_V2
    sbit LED = P1^0;
    #define LED_ON()  LED = 0
    #define LED_OFF() LED = 1
#else
    sbit LED = P2^0;
    #define LED_ON()  LED = 1
    #define LED_OFF() LED = 0
#endif

// ========== 功能模块裁剪 ==========
#define USE_LCD1602
#define USE_DS18B20
// #define USE stepper_motor  // 不启用步进电机

#ifdef USE_LCD1602
    #include "lcd1602.h"
#endif
```

---

## 十、`main()` 函数规范

```c
#include <reg51.h>

// ========== 函数声明 ==========
void System_Init(void);
void delay_ms(unsigned int ms);

// ========== 全局变量 ==========
volatile unsigned char sys_tick = 0;

// ========== 主函数 ==========
void main(void) {
    System_Init();       // ① 系统初始化

    while (1) {          // ② 无限主循环（必须！）
        // 主循环逻辑
    }
    // ③ main() 绝不能返回！
}

// ========== 系统初始化 ==========
void System_Init(void) {
    // 端口初始化
    P0 = 0xFF;
    P1 = 0xFF;
    P2 = 0xFF;
    P3 = 0xFF;

    // 定时器初始化
    TMOD = 0x01;         // T0模式1
    TH0 = 0x3C;  TL0 = 0xB0;  // 50ms @12MHz
    ET0 = 1;             // 允许T0中断
    TR0 = 1;             // 启动T0

    // 串口初始化
    SCON = 0x50;         // 模式1，允许接收
    TMOD |= 0x20;        // T1模式2
    TH1 = 0xFD;  TL1 = 0xFD;  // 9600bps @11.0592MHz
    TR1 = 1;             // 启动T1
    ES = 1;              // 允许串口中断

    // 开总中断
    EA = 1;
}
```

> [!danger] main() 三条铁律
> 1. ==不能有返回值==（`void main(void)`）
> 2. ==必须包含 `while(1)` 无限循环==
> 3. ==不能 `return`==（单片机没有操作系统可以返回）

---

## 十一、编译器控制指令

### 11.1 `#pragma` 常用指令

```c
// 存储模式
#pragma small       // 小模式（默认）
#pragma compact     // 紧凑模式
#pragma large       // 大模式

// 优化等级（Options → C51 → Optimization）
// #pragma OT(level, speedsize)
// level: 0~9, speedsize: 0=速度优先, 1=大小优先

// 禁止警告
#pragma warninglevel = 0    // 关闭所有警告

// 指定源文件编码
// 在Keil中默认支持GBK，如需UTF-8需在编辑器设置
```

### 11.2 `#pragma` 与链接器控制

```c
// 指定代码段起始地址
#pragma code

// 指定变量定位
unsigned char xdata buf[100] _at_ 0x2000;
```

---

## 十二、常见编译错误与警告速查

| 错误/警告 | 含义 | 常见原因 |
|-----------|------|----------|
| `ERROR 1` | 未定义的符号 | 变量/函数名拼写错误、缺少头文件 |
| `ERROR 2` | 语法错误 | 缺少分号、括号不匹配 |
| `ERROR 9` | 缺少 `#endif` | `#ifdef`/`#ifndef` 没有对应的 `#endif` |
| `ERROR 129` | 缺少函数原型 | 函数调用在定义/声明之前 |
| `ERROR 146` | 宏重定义 | `#define` 重复定义 |
| `ERROR 159` | 类型不匹配 | 函数参数/返回值类型错误 |
| `ERROR 183` | 不可修改的左值 | 对常量或表达式赋值 |
| `ERROR 202` | 未知的标识符 | 拼写错误 |
| `ERROR 223` | 非法指针操作 | 指针类型不匹配 |
| `ERROR 237` | 函数已定义 | 重复定义函数 |
| `WARNING 1` | 宏重定义 | `#define` 名称冲突 |
| `WARNING 206` | 缺少函数原型 | 函数未声明就调用 |
| `WARNING 275` | 表达式可能无效 | 误写 = 为 == |
| `WARNING 280` | 未引用的变量/函数 | 定义了但未使用 |

---

## 十三、SFR寄存器位速查表

### IE（中断允许寄存器）— `A8H`

```
EA  EX0  ET0  EX1  ET1  ES  --  --
D7  D0   D1   D2   D3   D4  D5  D6
```

| 位 | 置1效果 | 常用组合 |
|----|---------|----------|
| `EA=1` | 开总中断 | ==必须第一步== |
| `EX0=1` | 允许INT0 | `EA=1; EX0=1;` |
| `ET0=1` | 允许T0中断 | `EA=1; ET0=1;` |
| `EX1=1` | 允许INT1 | `EA=1; EX1=1;` |
| `ET1=1` | 允许T1中断 | `EA=1; ET1=1;` |
| `ES=1` | 允许串口中断 | `EA=1; ES=1;` |

### TCON（定时器控制寄存器）— `88H`

```
TF1  TR1  TF0  TR0  IE1  IT1  IE0  IT0
D7   D6   D5   D4   D3   D2   D1   D0
```

| 位 | 置1效果 |
|----|---------|
| `TR0=1` | 启动定时器0 |
| `TR1=1` | 启动定时器1 |
| `IT0=1` | INT0下降沿触发（0=低电平） |
| `IT1=1` | INT1下降沿触发（0=低电平） |

### TMOD（定时器模式寄存器）— `89H`（不可位寻址）

```
GATE  C/T  M1  M0  |  GATE  C/T  M1  M0
◄──── T1 (高4位) ────►  ◄──── T0 (低4位) ────►
```

| M1 | M0 | 模式 | 常用值 |
|----|----|------|--------|
| 0 | 1 | 16位定时器 | `TMOD = 0x01;`（T0模式1） |
| 1 | 0 | 8位自动重装 | `TMOD = 0x20;`（T1模式2，串口用） |

### SCON（串口控制寄存器）— `98H`

```
SM0  SM1  SM2  REN  TB8  RB8  TI  RI
D7   D6   D5   D4   D3   D2   D1  D0
```

| 常用设置 | 含义 |
|----------|------|
| `SCON = 0x50;` | 模式1（SM0=0,SM1=1），REN=1允许接收 |
| `SM2=1` | 多机通信模式 |
| `RI=0;` | 软件清除接收标志 |
| `TI=0;` | 软件清除发送标志 |

---

## 十四、代码风格最佳实践

```c
// ========== 推荐的文件结构 ==========

// ===== config.h =====
#ifndef __CONFIG_H
#define __CONFIG_H

#include <reg51.h>
#include <intrins.h>

// 类型定义
typedef unsigned char  uint8;
typedef unsigned int   uint16;
typedef unsigned long  uint32;

// 引脚定义
sbit LED  = P1^0;
sbit KEY  = P3^2;
sbit BEEP = P1^5;

// 常量定义
#define FOSC        11059200UL
#define UART_BAUD   9600

#endif

// ===== delay.h =====
#ifndef __DELAY_H
#define __DELAY_H
#include "config.h"
void delay_ms(uint16 ms);
void delay_us(uint16 us);
#endif

// ===== delay.c =====
#include "delay.h"
void delay_ms(uint16 ms) {
    uint16 i, j;
    for (i = ms; i > 0; i--)
        for (j = FOSC / 12000; j > 0; j--);
}

// ===== main.c =====
#include "config.h"
#include "delay.h"

void System_Init(void);

void main(void) {
    System_Init();
    while (1) {
        // ...
    }
}

void System_Init(void) {
    LED = 1;
    BEEP = 1;
    // ...
}
```

> [!tip] 代码规范要点
> 1. 每个模块都有 `.h` 和 `.c` 文件
> 2. `.h` 文件用 `#ifndef` 保护
> 3. 用 `typedef` 简化类型名
> 4. 用 `#define` 定义引脚和常量
> 5. 函数先声明后使用
> 6. 全局变量加 `volatile`（中断共享时）
