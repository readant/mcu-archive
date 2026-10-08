# 01 · Arduino 开发环境搭建

> 本篇是 ESP32-S3 Arduino 框架的环境搭建实录。
> IDF 环境（主线）见 [05-搭建开发环境](../../正点原子ESP32-S3-IDF教程笔记/A-环境与基础外设/01-09-基础入门/05-搭建开发环境.md)。

---

## 步骤

### 1. 安装 Arduino IDE

下载并安装 Arduino IDE（1.8.x 或 2.x 均可，2.x 界面更现代）。

![Arduino IDE 界面](./assets/arduino-ide-1.png)

### 2. 添加 ESP32 开发板支持

打开 **文件 → 首选项**，在「附加开发板管理器网址」中填入：

```
https://espressif.github.io/arduino-esp32/package_esp32_index.json
```

![首选项配置开发板网址](./assets/arduino-ide-2.png)

### 3. 安装 ESP32 开发板包

**工具 → 开发板 → 开发板管理器**，搜索 `esp32` 并安装（安装体积较大，耐心等待）。

### 4. 选择开发板

**工具 → 开发板 → ESP32S3 Dev Module**。

> ⚠️ 选错板卡型号会导致「编译通过但烧录后无反应」，这是最常见的坑。

---

## 需要手动安装的库

以下库**不随仓库收录**，需在「管理库」中自行安装：

| 库 | 用途 | 用在哪 |
| :--- | :--- | :--- |
| **TFT_eSPI** | ST7789 SPI 彩屏驱动 | `03-tft/*` |
| **TJpg_Decoder** | JPEG 解码 | TFT 视频流 / 图片 |
| **U8g2** | OLED 字库与图形 | `02-oled/*` |

> 💡 TFT_eSPI 装好后**必须改 `User_Setup.h`**，关键宏配置抄录在
> 仓库 `ESP32-S3/Arduino/alientek-dnesp32s3/README.md`，照着改，否则花屏/白屏。

---

> 📌 环境就绪后，从 `01-basic/01_led` 开始跑第一个例程。
