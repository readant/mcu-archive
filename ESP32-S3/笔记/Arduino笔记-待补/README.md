# Arduino 框架笔记（待补）

> 本目录存放 ESP32-S3 **Arduino 框架**的学习笔记。
> IDF 框架（主线）的完整 64 篇笔记见 [../正点原子ESP32-S3-IDF教程笔记](../正点原子ESP32-S3-IDF教程笔记)。

---

## 📌 为什么内容较少

本仓库的 ESP32-S3 学习以 **ESP-IDF 为主、Arduino 为辅**：

- **IDF** 是正式项目与系统级开发的工具链，笔记已完整覆盖 64 章
- **Arduino** 主要用于**快速原型**与验证想法，笔记按需补充

因此本目录目前内容有限，属正常状态。

---

## 📂 现有内容

| 目录 | 内容 |
| :--- | :--- |
| [环境搭建](./环境搭建/01-Arduino环境搭建.md) | Arduino IDE 安装、开发板配置、必装库 |
| [30-C和CPP语言基础](./30-C和CPP语言基础/01-数据类型.md) | Arduino 语境下的 C/C++ 基础 |

---

## 🔗 相关代码

Arduino 例程（11 个 sketch）在 [`ESP32-S3/Arduino/`](../../Arduino)：

| 分组 | sketch | 内容 |
| :--- | :--- | :--- |
| 01-basic | `00_hello_world` / `01_led` / `02_key` | 串口 / LED / 按键 |
| 02-oled | `i2c_scanner` / `oled_learning` / `oled_final` | OLED 显示（5 个） |
| 03-tft | `TFT1` / `TFT_Audio_Demo` / `TFT_WiFi_Stream` | TFT 彩屏（3 个） |

> 板卡命名规范与库依赖说明见 [`Arduino/README.md`](../../Arduino/README.md)。

---

## 📝 待补清单

- [ ] `01-为什么选择ESP32-S3`（与 IDF 笔记 [03-ESP32-S3基础知识](../正点原子ESP32-S3-IDF教程笔记/A-环境与基础外设/01-09-基础入门/03-ESP32-S3基础知识.md) 内容互补）
- [ ] Arduino 与 IDF 的取舍对比
- [ ] 常用 Arduino API 速查（`pinMode` / `digitalWrite` / `analogRead` 等）
- [ ] 与 IDF 工程的互转方法（`.ino` → `main.cpp`）
