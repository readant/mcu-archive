# STM32F103C8T6

入门型号占位目录。当前没有实物板子，这里先把「型号 → 工程」的目录约定和构建流程跑通。

## 芯片

| 项目 | 参数 |
|---|---|
| 内核 | Cortex-M3，最高 72 MHz |
| Flash | 64 KB |
| RAM | 20 KB |
| 封装 | LQFP48 |
| 常见板卡 | Blue Pill 蓝板、正点原子 Mini、野火指南者 |

## 目录

```
STM32F103C8T6/
└── 01-blink/           # 第一个工程：PC13 闪烁，验证工具链
    ├── CMakeLists.txt
    ├── CMakePresets.json     # Debug / Release 两套预设
    ├── cmake/                # ST 生成的目标描述（managed file，不要手改）
    ├── Inc/                  # 自己的头文件
    ├── Src/                  # main.c + 启动文件 + 系统调用
    └── stm32f103x8_flash.ld  # 链接脚本（64 KB Flash 版本）
```

## 怎么编译

```powershell
cd 01-blink
cmake --preset Debug        # 首次配置，生成 build/Debug
cmake --build --preset Debug
```

产物：`build/Debug/01-blink.elf`（当前 1.1 KB Flash / 1.9 KB RAM）。

前提是 PATH 里有 `arm-none-eabi-gcc`、`cmake`、`ninja`，换机器后先跑一次：

```powershell
pwsh -File D:\APP\STM32\setup-env.ps1
```

## 怎么仿真（Wokwi）

`01-blink/diagram.json` 里放的是 `board-stm32-bluepill`，对应 STM32F103C8T6，板载 LED 就接在 PC13——和 `main.c` 里的 `LED_PORT_ID = 2 / LED_PIN = 13` 完全一致，不用额外接线。

`01-blink/wokwi.toml` 指定固件为 `build/Debug/01-blink.elf`，所以要**先编译再仿真**：

```powershell
cd 01-blink
cmake --preset Debug
cmake --build --preset Debug
```

两种跑法：

| 方式 | 说明 |
|---|---|
| VS Code 内 | 装 Wokwi 扩展，打开 `01-blink` 目录，`Wokwi: Start Simulator`。STM32 仿真需要 license，扩展会提示 |
| wokwi.com 在线 | 新建 STM32 Blue Pill 项目，粘贴 `diagram.json` 和 `main.c`，免费可直接跑 |

Wokwi 对 F103C8 的支持情况：GPIO、SysTick、USART、I2C、SPI、定时器、EXTI 已支持；DMA、RTC、IWDG、PWR 未实现。本工程只用到 GPIO + SysTick，在支持范围内。

## 怎么新增一个工程

```powershell
cube ide-project-create --destination .\<新工程名> --name <新工程名> --target-device STM32F103C8T6 --toolchain GCC
```

器件名必须写完整型号（`STM32F103C8T6`），写 `STM32F103C8` 或 `STM32F103C8Tx` 都会报 Device not found。

## 换板子要改什么

`Src/main.c` 顶部三个宏：

```c
#define LED_PORT_ID     2    /* 0=PA 1=PB 2=PC */
#define LED_PIN         13U
#define LED_ACTIVE_LOW  1    /* 板载 LED 低电平点亮就填 1 */
```

## 注意

- 本型号只依赖 `Inc/stm32f103_min.h` 里的寄存器定义，没有引入 HAL，所以零外部依赖也能编译。
- 后面要做串口、定时器、ADC 这类外设时，再决定是继续裸机还是接 STM32CubeF1 的 HAL。
- `build/` 不进仓库。
