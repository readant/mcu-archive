# ESP32-S3 实例讲解

> 「实例讲解」是学习路线的**配套实战文档**，和 `笔记/` 下正点原子教程笔记互补：
> - `笔记/`：**API 与知识点**，告诉你"有什么、怎么调"；
> - `实例讲解/`：**现象 → 代码 → 原理 → 改动实验 → API 速查**，告诉你"为什么这段代码能让硬件动"。
>
> 每篇都基于仓库真实例程（`ESP-IDF-v5.3.x/` 或 `Arduino/alientek-dnesp32s3/`），代码可独立运行、已逐行核对。

---

## 📁 目录（按学习路线四阶段）

### [A · 环境与基础外设](./A-环境与基础外设)
| 篇 | 对照真实例程 | 框架 |
| :--- | :--- | :--- |
| [01-LED 闪烁实例讲解](./A-环境与基础外设/01-LED闪烁实例讲解.md) | `01-基础例程-camera/components/BSP/LED` | IDF |
| [02-按键输入与消抖实例讲解](./A-环境与基础外设/02-按键输入与消抖实例讲解.md) | `Arduino/.../01-basic/02_key` | Arduino |
| [03-I2C OLED 显示实例讲解](./A-环境与基础外设/03-I2C_OLED显示实例讲解.md) | `Arduino/.../02-oled/oled_final`（SSD1306） | Arduino |
| [04-SPI TFT 彩屏实例讲解](./A-环境与基础外设/04-SPI_TFT彩屏实例讲解.md) | `Arduino/.../03-tft/TFT1`（ST7789 + Sprite） | Arduino |

### [B · FreeRTOS 多任务](./B-FreeRTOS多任务)
| 篇 | 对照真实例程 | 核心知识点 |
| :--- | :--- | :--- |
| [01-多任务点灯实例讲解](./B-FreeRTOS多任务/01-多任务点灯实例讲解.md) | `FreeRTOS/01_Trends_task_creation` | `xTaskCreatePinnedToCore`、优先级抢占 |
| [02-队列传递数据实例讲解](./B-FreeRTOS多任务/02-队列传递数据实例讲解.md) | `FreeRTOS/06_Queue_operation` | `xQueueCreate/Send/Receive`、传值 vs 传指针 |
| [03-信号量与优先级翻转实例讲解](./B-FreeRTOS多任务/03-信号量与优先级翻转实例讲解.md) | `FreeRTOS/09·11·12` | 二值/互斥信号量、优先级继承修翻转 |
| [04-事件组与任务通知实例讲解](./B-FreeRTOS多任务/04-事件组与任务通知实例讲解.md) | `FreeRTOS/14·15` | `xEventGroupWaitBits`、`xTaskNotifyGive` |

### [C · WiFi 与网络](./C-WiFi与网络)
| 篇 | 对照真实例程 | 核心知识点 |
| :--- | :--- | :--- |
| [01-MQTT 上云实例讲解](./C-WiFi与网络/01-MQTT上云实例讲解.md) | `WiFi/08_WiFi_MQTT_ALIYUN` | IDF v5.3 `esp_mqtt_client_config_t` 新 API |
| [02-WiFi STA 连接实例讲解](./C-WiFi与网络/02-WiFi_STA连接实例讲解.md) | `WiFi/02_WiFi_STA` | 事件回调模型、`esp_wifi_connect` 自动重连 |
| [03-UDP 与 TCP 通信实例讲解](./C-WiFi与网络/03-UDP与TCP通信实例讲解.md) | `WiFi/05_UDP` · `06_TCPClient` | lwIP socket、`bind/sendto/connect/recv` |
| [04-SmartConfig 配网实例讲解](./C-WiFi与网络/04-SmartConfig配网实例讲解.md) | `WiFi/04_WiFi_SmartConfig` | 手机广播密码、`SC_STATUS_LINK` 落 NVS |

### [D · 显示视觉与 AI](./D-显示视觉与AI)
| 篇 | 对照真实例程 | 核心知识点 |
| :--- | :--- | :--- |
| [01-LVGL 移植与按钮实例讲解](./D-显示视觉与AI/01-LVGL移植与按钮实例讲解.md) | `LVGL/01_lvgl_transplant` | `lv_init`、移植三件套、`lv_timer_handler` 心跳 |
| [02-摄像头采集实例讲解](./D-显示视觉与AI/02-摄像头采集实例讲解.md) | `WiFi/09_WiFi_CAMERA`（OV2640） | `esp_camera_init`、`fb_get/fb_return` 双缓冲 |

---

## 🧱 每篇的固定结构

1. **现象** —— 上电后你实际会看到/测到什么
2. **最小可运行代码** —— 能直接烧录的精简版（标注对照的仓库例程）
3. **原理** —— 这段代码为什么有效（寄存器 / RTOS / 协议层面）
4. **改动实验** —— 几组"改一处、看变化"的小实验，动手验证理解
5. **API 速查** —— 本篇用到的核心函数一表备查

---

## 📌 当前进度

| 阶段 | 已完成篇数 | 状态 |
| :--- | :--- | :--- |
| A 环境与基础外设 | 4 篇 | ✅ 覆盖 LED / 按键 / OLED / TFT |
| B FreeRTOS 多任务 | 4 篇 | ✅ 覆盖 任务 / 队列 / 信号量 / 事件组·通知 |
| C WiFi 与网络 | 4 篇 | ✅ 覆盖 MQTT / STA / UDP·TCP / 配网 |
| D 显示视觉与 AI | 2 篇 | ✅ 覆盖 LVGL / 摄像头（AI 识别见笔记 56-64） |
| **合计** | **14 篇** | ✅ 全部对照真实例程核实 |

> 后续可继续补的主题（均已有对应例程支撑）：A 阶段定时器/PWM/串口、B 阶段软件定时器/时间片调度、C 阶段 AP 模式/HTTPS、D 阶段 esp-who 人脸检测。

---

## 🔗 关联入口

- 笔记总索引（含完整章节导航与 API 速查）：[`../笔记/README.md`](../笔记/README.md)
- 仓库主说明：[`../../README.md`](../../README.md)
- 飞书知识库「嵌入式学习路线」：`https://my.feishu.cn/wiki/LPo6wKJiQiDoLzkcL3CctygVnXe`
