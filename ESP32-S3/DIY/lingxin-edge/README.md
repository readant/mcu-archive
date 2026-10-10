# Lingxin Edge · 硬件侧

> 把 PC 端手语识别结果推送到 ESP32-S3，由板载 TFT 显示并给出提示。
> **本目录只放硬件相关的内容**：固件工程、接线、引脚实测、板级调试记录。

[← 返回 ESP32-S3 阶段](../README.md) ｜ [← 返回仓库首页](../../../README.md)

---

## 一、这个项目在整体中的位置

整个系统分两处存放，**职责边界清晰，不要混**：

| 位置 | 放什么 | 说明 |
|---|---|---|
| **本目录**（`mcu-archive/ESP32-S3/DIY/lingxin-edge/`） | 硬件侧：ESP-IDF 固件、接线表、引脚实测、板级调试 | 硬件归硬件仓库 |
| **`Lingxin/iot/`**（另一仓库） | 软件侧：PC 端 bridge 脚本、项目级方案与环境文档 | 软件归 Lingxin |

**方案、架构、开发环境、实施计划**这四份文档都在 Lingxin 侧，别在本地重建：

- [`Lingxin/iot/docs/01-方案与架构.md`](../../../../Lingxin/iot/docs/01-方案与架构.md)
- [`Lingxin/iot/docs/02-开发环境.md`](../../../../Lingxin/iot/docs/02-开发环境.md)
- [`Lingxin/iot/docs/03-实施计划.md`](../../../../Lingxin/iot/docs/03-实施计划.md)

一句话方案：**算力留在 PC，S3 只做「解码 + 显示 + 提示」。**
PC 把识别结果渲染成 240×320 的 JPEG 卡片，通过 `POST /frame` 下发，S3 解码后刷到 TFT。

---

## 二、硬件清单

| 项 | 型号 / 规格 | 状态 |
|---|---|---|
| 主控板 | 正点原子 ESP32-S3 开发板（DNESP32S3） | 已有 |
| 显示 | SPI 接口 TFT 彩屏，320×240 | 已有 |
| 摄像头 | OV2640 / OV5640 | **无**（当前方案不需要；P5 可选加装） |
| 网络 | 2.4G WiFi | 板载（**不支持 5G**） |

---

## 三、目录结构

```
lingxin-edge/
├── README.md                    ← 本文件
├── docs/
│   └── 01-wiring-and-pins.md    ← P0 阶段产出，实机接线的唯一真相源
├── tools/
│   └── send_test_image.py       ← 测试图生成与推送（含 --repeat 压测）
└── firmware/                    ← ESP-IDF 工程根（P1 阶段建立）
```

---

## 四、⚠️ WiFi 凭据处理约定（重要）

**绝对不要把真实的 WiFi 名称和密码提交进仓库。** 本仓库是公开的。

约定如下：

- 凭据写在独立的头文件里，例如 `firmware/esp32s3-edge/main/wifi_config.h`；
- 该文件**加入 `.gitignore`，永不提交**；
- 同时提供一个 `wifi_config.example.h`（内容为占位符）入库，供他人参考；
- 代码中以 `#include "wifi_config.h"` 引用，不得内联硬编码。

Arduino 侧的 P0 基线同样适用：改原例程的 `ssid` / `password` 用于本地调试后，
**提交前必须还原为占位符**。

> 现有的 `Arduino/alientek-dnesp32s3/03-tft/TFT_WiFi_Stream/` 是官方例程，
> 其中凭据为教程占位值，可以直接参考其写法，但不要把自己的真实凭据写进去提交。

完整的版本控制约定（提交前检查清单、commit 规范、回退方法）见
[Lingxin/iot/docs/04-版本控制约定.md](../../../../Lingxin/iot/docs/04-版本控制约定.md)。

---

## 五、待办（P0 · 硬件与链路基线）

P0 的目标是**不写任何新代码**，用现成的 Arduino 例程证明硬件、接线、网络、刷屏全部正常。

- [ ] 安装 USB 转串口驱动，设备管理器确认 COM 口无黄色感叹号
- [ ] 开启电脑移动热点（2.4G）
- [ ] 烧录 `Arduino/alientek-dnesp32s3/03-tft/TFT_WiFi_Stream/`，记录屏幕显示的 IP
- [ ] 运行 `send_image.py`，确认 TFT 能显示图片
- [ ] 运行 `send_video.py`，记录实测帧率
- [ ] **填写 `docs/01-接线与引脚实测.md`** ← P0 最重要的产出

**为什么接线表这么重要**：仓库 [`pins.md`](../../pins.md) 记录的板载引脚，
与 `TFT_WiFi_Stream` 例程实际使用的杜邦线引脚是**两套不同的方案**。
后续所有固件开发的依据必须是实机实测的结果，不能靠推断。

---

## 六、开发环境

ESP-IDF v5.4.4 已安装在本机：

| 项 | 路径 |
|---|---|
| IDF 框架 | `D:\APP\Espressif\frameworks\esp-idf-v5.4.4` |
| 工具链根 | `D:\APP\Espressif`（`IDF_TOOLS_PATH`） |
| 激活方式 | `source /d/APP/Espressif/frameworks/esp-idf-v5.4.4/export.sh` |

```bash
cd firmware/<工程名>
idf.py set-target esp32s3
idf.py build
idf.py -p COMx flash monitor
```

完整环境说明与**环境自检清单**见 [Lingxin/iot/docs/02-开发环境.md](../../../../Lingxin/iot/docs/02-开发环境.md)。

---

## 七、已知的坑（开工前先看一遍）

| 坑 | 后果 | 处理 |
|---|---|---|
| TFT `CS=10` 与 ES8388 I2S 的 `DO=10` **引脚冲突** | 加音频时屏与音频不能共存 | P3 加提示音前先为 TFT 换 CS 引脚 |
| RGB565 帧缓冲 240×320×2 ≈ **150 KB** | 未启用 PSRAM 会花屏或重启 | 确认 `sdkconfig` 中 PSRAM 已开 |
| `ESP-IDF-v5.3.x/` 下的例程 vs 本机 **v5.4.4** | 打开旧工程触发配置迁移 | `rm sdkconfig && idf.py fullclean && idf.py set-target esp32s3` |
| SPILCD 驱动**没有图片显示函数** | 无法直接刷图 | P1 需自写 `spilcd_show_pic()`，约 40 行 |
| GPIO 7 / 16 / 18 被 TFT 占用 | 未来加摄像头时冲突 | 加摄像头需改用板载 SPI2 引脚组（12/11/13/21/40） |

---

*最后更新：2026-10-08 ｜ 状态：P0 未开始*
