# ESP32-S3 · 万物互联的起点

> *从控制一颗 LED，到连接整个世界。*

[← 返回首页](../README.md)

> **编码约定：本阶段源码一律 UTF-8**（与 C51/C52 的 GBK 分轨，勿混用）。
> 环境总表见 [根 README](../README.md#-环境与编码约定)。

---

## 一句话现状

正点原子 ESP32-S3 开发板（DNESP32S3）的配套学习仓库，**ESP-IDF v5.3.x 为主，Arduino 为辅**。

- 硬件平台：正点原子 ESP32-S3 开发板
- 主工具链：ESP-IDF v5.3.x（兼容 v5.4）
- 辅助工具链：Arduino IDE（`ESP32S3 Dev Module`，板载 LED = **GPIO1**）
- 工程总数：**39 个**（28 个 IDF 工程 + 11 个 Arduino sketch）

---

## 📌 板载资源与引脚

完整引脚速查表见 [`pins.md`](pins.md)。

常用资源一句话版：

| 资源 | 关键 GPIO / 扩展 IO | 备注 |
| :--- | :--- | :--- |
| 用户 LED | **GPIO 1** | — |
| BOOT 按键 | **GPIO 0** | Arduino `01-basic/02_key` 的 `KEY_PIN` 就是它 |
| I2C0（XL9555 / ES8388） | SDA=GPIO41，SCL=GPIO42 | — |
| I2C1（摄像头 SCCB / 触摸） | SDA=GPIO39，SCL=GPIO38 | — |
| SPI2（SD + SPILCD） | SCK=12 / MOSI=11 / MISO=13；SD_CS=2；LCD_CS=21 / DC=40 | P5 跳线帽短接 `IO_SET↔LCD_DC` |
| 摄像头 DVP | D0~D7=4,5,6,7,15,16,17,18；VSYNC=47；HREF=48；PCLK=45 | PWDN/RESET 由 XL9555 P0_4/P0_5 控制 |
| 音频 ES8388 | I2C0；I2S BCK=46 / WS=9 / DO=10 / DI=14 / MCLK=3 | — |
| XL9555 INT | **GPIO 0**（需 P5 跳线帽短接 `IIC_INT`） | 旧代码错写为 GPIO40，已修正；GPIO40 是 LCD_DC/触摸 INT |

---

## 📁 目录结构

```
ESP32-S3/
├── README.md                       ← 本文件
├── pins.md                         ← 板载引脚速查
├── 笔记/                           ← 【学习笔记】64 篇教程配套笔记 + 索引
│   ├── README.md                   笔记总索引
│   ├── 正点原子ESP32-S3-IDF教程笔记/  A/B/C/D 四阶段分组
│   └── Arduino笔记-待补/            Arduino 框架笔记
├── 实例讲解/                        ← 【实例讲解】现象→代码→原理→改动实验（实战配套）
│   ├── README.md                   实例讲解总索引
│   └── A·B·C 三阶段样板各 1 篇
│
├── DIY/                            ← 【自制项目】独立完成的完整项目（区别于教程例程）
│   └── lingxin-edge/               ESP32-S3 手语识别联网终端（PC 侧在 Lingxin 仓库）
│
├── Arduino/                        ← Arduino 框架（快速原型）
│   ├── README.md                   ← 板卡命名规范 / 公共库说明
│   ├── libraries/                  ← 公共库（不入库，自行安装，见 Arduino/README.md）
│   └── alientek-dnesp32s3/         ← 正点原子 DNESP32-S3
│       ├── 01-basic/               串口 / LED / 按键（3 个 sketch）
│       ├── 02-oled/                OLED 屏：I2C 扫描 + 学习实验 + 成品（5 个 sketch）
│       └── 03-tft/                 TFT 彩屏：动画 / 音画同步 / WiFi 视频流（3 个 sketch）
│
├── tools/                          ← PC 端辅助工具（非固件工程）
│   ├── mcp-calculator/             MCP 协议示例（计算器等）
│   └── xiaozhi-host/               小智配套主机侧 Python（配网/联网查询等）
│
└── ESP-IDF-v5.3.x/                 ← ESP-IDF 原生开发
    ├── 01-基础例程-camera/          摄像头采集 + LCD 显示（含 esp32-camera 组件）
    ├── 02-扩展例程-IDF版/
    │   ├── FreeRTOS/               18 个 RTOS 实验（见下表）
    │   ├── WiFi/                   9 个网络实验（见下表）
    │   ├── AI/esp-who/             Espressif 人脸/AI 框架（待深入学习）
    │   └── LVGL/                   1 个 GUI 实验
    ├── 03-xiaozhi-ai/
    │   └── xiaozhi-esp32/          小智 AI 语音助手固件（待深入学习）
```

---

## 🧵 FreeRTOS 例程（18 个）

目录：`ESP-IDF-v5.3.x/02-扩展例程-IDF版/FreeRTOS/`

| # | 目录 | 内容 |
|:--|:---|:---|
| 01 | `01_Trends_task_creation_and_deletion` | 任务创建与删除（**动态**方法） |
| 02 | `02_Static_task_creation_and_deletion` | 任务创建与删除（**静态**方法） |
| 03 | `03_Task_suspension_and_recovery` | 任务挂起与恢复 |
| 04 | `04_Insertion_and_deletion_list_items` | 列表项的插入与删除 |
| 05 | `05_Time_slice_scheduling` | 时间片调度 |
| 06 | `06_Queue_operation` | 队列操作 |
| 07 | `07_Queue_Set` | 队列集 |
| 08 | `08_Queue_Set_Simulation_Event_Flags` | 队列集模拟事件标志位 |
| 09 | `09_Binary_semaphore_operation` | 二值信号量 |
| 10 | `10_Counting_type_semaphore_operation` | 计数型信号量 |
| 11 | `11_Priority_inversion` | 优先级翻转（经典反例） |
| 12 | `12_Mutex_semaphore` | 互斥信号量（解决优先级翻转） |
| 13 | `13_Software_Timers` | 软件定时器 |
| 14 | `14_Event_flag` | 事件标志组 |
| 15 | `15_Task_notification_simulation_binary_semaphore` | 任务通知模拟二值信号量 |
| 16 | `16_Task_notification_analog_count_semaphore` | 任务通知模拟计数型信号量 |
| 17 | `17_Task_notification_simulation_message_email` | 任务通知模拟消息邮箱 |
| 18 | `18_Task_notification_simulation_event_flag_group` | 任务通知模拟事件标志组 |

> 📌 每个工程的核心逻辑都在 `main/APP/freertos_demo.c`，入口 `main/main.c`。
> 11 → 12 是配套的：先看优先级翻转有多坑，再看互斥量怎么救。

---

## 📡 WiFi 例程（9 个）

目录：`ESP-IDF-v5.3.x/02-扩展例程-IDF版/WiFi/`

| # | 目录 | 内容 | 关键技术 |
|:--|:---|:---|:---|
| 01 | `01_WiFi_SCAN` | WiFi 扫描 | STA 模式 |
| 02 | `02_WiFi_STA` | 连接路由器 | STA 模式 |
| 03 | `03_WiFi_AP` | 创建热点 | AP 模式 |
| 04 | `04_WiFi_SmartConfig` | 一键配网 | SmartConfig / Airkiss |
| 05 | `05_WiFi_UDP` | UDP 通信 | lwIP socket |
| 06 | `06_WiFi_TCPClient` | TCP 客户端 | lwIP socket |
| 07 | `07_WiFi_TCPServer` | TCP 服务器 | lwIP socket |
| 08 | `08_WiFi_MQTT_ALIYUN` | 接入阿里云 IoT | MQTT 协议 |
| 09 | `09_WiFi_CAMERA` | 网络摄像头 | 摄像头 + TCP 推流 |

> **说明**：以上各例程中的 SSID、密码（如 `ALIENTEK-YF`、`aa123456789`），以及 08 例程的
> 阿里云 IoT 三元组，**均为正点原子随例程发放的示例值**，不是真实凭据。
> 本仓库保留原值，以与官方例程保持一致；实际使用时请替换为自己的配置。

---

## 🖥️ 其他 IDF 工程

| 目录 | 内容 |
|:---|:---|
| `01-基础例程-camera` | OV 系列摄像头采集 → SPI LCD 实时显示。自带 `esp32-camera` 组件（位于 `components/Middlewares/`） |
| `02-扩展例程-IDF版/LVGL/01_lvgl_transplant` | RGB 接口 LCD 驱动 + LVGL 移植，含触摸（TOUCH）与 XL9555 扩展 IO |

---

## 🔌 Arduino 例程（11 个 sketch）

目录：`Arduino/alientek-dnesp32s3/`（板卡与命名规范见 [`Arduino/README.md`](./Arduino/README.md)）

| 分组 | sketch | 内容 |
|:--|:---|:---|
| 01-basic | `00_hello_world` | 串口打印 |
| 01-basic | `01_led` | LED 闪烁（`led.cpp` / `led.h`） |
| 01-basic | `02_key` | 按键输入 + LED（`key.cpp` / `key.h`） |
| 02-oled | `i2c_scanner` | I2C 地址扫描调试工具 |
| 02-oled | `oled_final` | OLED 成品显示 |
| 02-oled | `oled_learning`（3 个 case） | 中文显示 / 波形 / 格言，配套[入门教学文档](./Arduino/alientek-dnesp32s3/02-oled/oled_learning/ESP32S3-OLED入门教学文档.md) |
| 03-tft | `TFT1` | ST7789 粒子动画 demo |
| 03-tft | `TFT_Audio_Demo` | TFT 显示 + I2S 音画同步 |
| 03-tft | `TFT_WiFi_Stream` ⭐ | WiFi 实时推流到屏幕（配 `send_video/image/gif.py`） |

> 依赖库 `TFT_eSPI` / `TJpg_Decoder` / `U8g2` 放在 `Arduino/libraries/`，**不随仓库收录**，需自行安装；
> TFT_eSPI 的 `User_Setup.h` 关键配置已抄录在 [alientek-dnesp32s3/README.md](./Arduino/alientek-dnesp32s3/README.md)，照着改即可。

---

## 🛠️ 怎么用

### ESP-IDF 工程（推荐 VS Code + ESP-IDF 插件）

每个工程都是**独立的标准 IDF 工程**，可直接打开编译：

```bash
cd "ESP32-S3/ESP-IDF-v5.3.x/02-扩展例程-IDF版/FreeRTOS/01_Trends_task_creation_and_deletion"
idf.py set-target esp32s3
idf.py build
idf.py -p COMx flash monitor      # COMx 换成实际串口
```

工程自带 `.vscode/` 与 `.devcontainer/`，VS Code 打开即用。

**关于 `sdkconfig`**：仓库只保留 `sdkconfig.defaults`；clone 后请先执行一次 `idf.py build` 生成本机配置。分区表用 `partitions-16MiB.csv`（16MB Flash）。

### Arduino 工程

1. Arduino IDE → 首选项 → 附加开发板管理器网址：
   ```
   https://espressif.github.io/arduino-esp32/package_esp32_index.json
   ```
2. 开发板管理器搜 `esp32` 并安装，选择 **ESP32S3 Dev Module**
3. 打开 `Arduino/alientek-dnesp32s3/01-basic/01_led/01_led.ino` 上传（Arduino 要求 `.ino` 文件名与所在目录同名，改名时记得同步）

---

## 📚 配套学习笔记

本阶段的**教程笔记**（正点原子《ESP32-S3 使用指南 IDF 版》全 64 章）在 [`笔记/`](./笔记) 目录，
按学习路线四阶段分组：

| 分组 | 章节 | 篇数 |
| :--- | :--- | ---: |
| [A · 环境与基础外设](./笔记/正点原子ESP32-S3-IDF教程笔记/A-环境与基础外设) | 00–32 | 34 |
| [B · FreeRTOS 多任务](./笔记/README.md#-关于-freertos) | 见仓库 FreeRTOS 例程 | — |
| [C · WiFi 与网络](./笔记/正点原子ESP32-S3-IDF教程笔记/C-WiFi与网络) | 44–55 | 12 |
| [D · 显示视觉与 AI](./笔记/正点原子ESP32-S3-IDF教程笔记/D-显示视觉与AI) | 33–43, 56–64 | 20 |

👉 **[笔记总索引（含完整章节导航与 API 速查）](./笔记/README.md)**

---

## 🛠 实例讲解（实战配套）

笔记讲「有什么、怎么调」，**实例讲解**讲「为什么这段代码能让硬件动」——
每篇固定五段：现象 → 最小可运行代码 → 原理 → 改动实验 → API 速查，代码均基于仓库真实例程。

| 阶段 | 实例讲解（已落地） | 说明 |
| :--- | :--- | :--- |
| [A · 环境与基础外设](./实例讲解/A-环境与基础外设) | [01-LED](./实例讲解/A-环境与基础外设/01-LED闪烁实例讲解.md) · [02-按键消抖](./实例讲解/A-环境与基础外设/02-按键输入与消抖实例讲解.md) · [03-OLED](./实例讲解/A-环境与基础外设/03-I2C_OLED显示实例讲解.md) · [04-TFT](./实例讲解/A-环境与基础外设/04-SPI_TFT彩屏实例讲解.md) | 4 篇，对照 `led.c` / `02_key` / `oled_final` / `TFT1` |
| [B · FreeRTOS 多任务](./实例讲解/B-FreeRTOS多任务) | [01-多任务点灯](./实例讲解/B-FreeRTOS多任务/01-多任务点灯实例讲解.md) · [02-队列](./实例讲解/B-FreeRTOS多任务/02-队列传递数据实例讲解.md) · [03-信号量/优先级翻转](./实例讲解/B-FreeRTOS多任务/03-信号量与优先级翻转实例讲解.md) · [04-事件组/任务通知](./实例讲解/B-FreeRTOS多任务/04-事件组与任务通知实例讲解.md) | 4 篇，对照 `FreeRTOS/01·06·09·11·12·14·15` |
| [C · WiFi 与网络](./实例讲解/C-WiFi与网络) | [01-MQTT](./实例讲解/C-WiFi与网络/01-MQTT上云实例讲解.md) · [02-STA连接](./实例讲解/C-WiFi与网络/02-WiFi_STA连接实例讲解.md) · [03-UDP/TCP](./实例讲解/C-WiFi与网络/03-UDP与TCP通信实例讲解.md) · [04-SmartConfig](./实例讲解/C-WiFi与网络/04-SmartConfig配网实例讲解.md) | 4 篇，对照 `WiFi/08·02·05·06·04` |
| [D · 显示视觉与 AI](./实例讲解/D-显示视觉与AI) | [01-LVGL](./实例讲解/D-显示视觉与AI/01-LVGL移植与按钮实例讲解.md) · [02-摄像头](./实例讲解/D-显示视觉与AI/02-摄像头采集实例讲解.md) | 2 篇，对照 `LVGL/01` / `WiFi/09`（OV2640） |

**共 14 篇**，全部对照仓库真实例程逐行核实。

👉 **[实例讲解总索引](./实例讲解/README.md)**

---

## 📚 从 51 到 ESP32，思维方式的转变

| | 51 单片机 | ESP32-S3 |
|:---|:---|:---|
| 编程模型 | 裸机轮询 | 多任务 / RTOS |
| 资源管理 | 手动配置寄存器 | HAL 库 / 驱动框架 |
| 通信方式 | UART 串口 | WiFi + MQTT + HTTP |
| 开发节奏 | 编译→烧录→看现象 | 编译→烧录→看串口日志 |
| 调试手段 | 看 LED / 数码管 | 串口打印 + 逻辑分析仪 |

**核心转变**：从"控制硬件"到"构建系统"。FreeRTOS 那 18 个实验就是为这个转变准备的。

---

## 🎯 学习进度

### 已完成
- [x] 环境搭建（Arduino IDE + ESP-IDF 双环境）
- [x] GPIO 输入输出（LED / 按键）
- [x] OLED 显示（I2C 扫描 → 中文/波形实验 → 成品）
- [x] TFT 彩屏（ST7789 驱动 → 音画同步 → WiFi 视频流）
- [x] FreeRTOS 全套机制（任务 / 队列 / 信号量 / 事件组 / 任务通知）
- [x] WiFi STA / AP / SmartConfig 配网
- [x] TCP / UDP socket 编程
- [x] MQTT 上云（阿里云 IoT）
- [x] 摄像头采集 + LCD 显示
- [x] LVGL 移植

### 进行中
- [ ] esp-who 人脸识别（见 `02-扩展例程-IDF版/AI/esp-who/`）
- [ ] 小智 AI 语音助手（见 `03-xiaozhi-ai/xiaozhi-esp32/`）

### 想做的项目
- [ ] 智能环境监测（温湿度 + 气压 + 光照，数据上云）
- [ ] 远程灯控（手机 APP 控制 LED / 继电器）
- [ ] 数据可视化看板

---

*这一阶段从"点亮一颗 LED"走到了"跑 FreeRTOS + 连 WiFi + 上云"。代码会持续更新。*

[← 返回首页](../README.md)
