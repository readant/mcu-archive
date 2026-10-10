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

**全部五份项目文档都在 Lingxin 侧，别在本地重建**：

- [`01 · 方案与架构`](../../../../Lingxin/iot/docs/01-architecture.md) —— v1 单节点方案与接口契约
- [`02 · 开发环境`](../../../../Lingxin/iot/docs/02-environment.md) —— 环境选型与自检清单
- [`03 · 实施计划`](../../../../Lingxin/iot/docs/03-roadmap.md) —— v2 路线（M1–M8）
- [`04 · 版本控制约定`](../../../../Lingxin/iot/docs/04-version-control.md) —— 提交纪律与回退方法
- [`05 · 系统深化设计`](../../../../Lingxin/iot/docs/05-deepening-design.md) —— **协议契约、设备身份、深化路线**

一句话方案：**算力留在 PC，S3 只做「解码 + 显示 + 提示」。**
PC 把识别结果渲染成 240×320 的 JPEG 卡片下发，S3 解码后刷到 TFT。

---

## 二、硬件清单

| 项 | 型号 / 规格 | 状态 |
|---|---|---|
| 主控板 | 正点原子 ESP32-S3 开发板（DNESP32S3） | 已有 |
| 显示 | SPI 接口 TFT 彩屏，320×240 | 已有 |
| 音频 | ES8388 编解码器 + I2S | 板载（M3 接入） |
| 摄像头 | OV2640 / OV5640 | **无**（当前方案不需要；M8 可选加装） |
| 网络 | 2.4G WiFi | 板载（**不支持 5G**） |

---

## 三、目录结构

```
lingxin-edge/
├── README.md                    ← 本文件
├── docs/
│   └── 01-wiring-and-pins.md    ← 实机接线的唯一真相源（P0 实测已填）
├── tools/
│   └── send_test_image.py       ← 测试图生成与推送（含 --repeat 压测）
└── firmware/                    ← ESP-IDF 工程根（M1 建立）
```

---

## 四、⚠️ WiFi 凭据处理约定（重要）

**绝对不要把真实的 WiFi 名称和密码提交进仓库。** 本仓库是公开的。

约定如下：

- 凭据写在独立的头文件里，例如 `firmware/esp32s3-edge/main/wifi_config.h`；
- 该文件**加入 `.gitignore`，永不提交**；
- 同时提供一个 `wifi_config.example.h`（内容为占位符）入库，供他人参考；
- 代码中以 `#include "wifi_config.h"` 引用，不得内联硬编码。

Arduino 侧的基线同样适用：改原例程的 `ssid` / `password` 用于本地调试后，
**提交前必须还原为占位符**。

> **注意区分「示例值」与「真实凭据」**：官方例程（IDF 的 WiFi 例程、阿里云三元组）
> 里的值是正点原子随例程发放的**示例值**，应保持原样，不要改成占位符——
> 那是过度处置，会破坏与官方例程的可对照性。只有**自己写的代码**里的真实凭据才需要外置。
> 判定方法：与官方原包 `ESP-IDF-v5.3.x/99-资料包/4，扩展例程-IDF版.zip` 逐字节比对。

完整的版本控制约定见
[`Lingxin/iot/docs/04-version-control.md`](../../../../Lingxin/iot/docs/04-version-control.md)。

---

## 五、进度

### ✅ P0 · 硬件与链路基线（2026-10-09 完成）

用现成的 Arduino 例程验证硬件、接线、网络、刷屏，**不写新代码**。
实测数据已全部填入 [`docs/01-wiring-and-pins.md`](docs/01-wiring-and-pins.md)。

| 检查项 | 结果 |
|---|---|
| 引脚 | MOSI=16 / SCLK=18 / CS=10 / DC=7，ST7789，240×320 |
| 网络 | 连上电脑移动热点 `192.168.137.x` |
| 刷屏 | JPEG 解码 → TFT 显示，实测吞吐 **4.7 FPS** |
| 稳定性 | 连续推送无花屏、无重启 |

**P0 暴露并修复的两个隐藏缺陷**（不实测发现不了，详见坑位表）：

1. `jpegBuf[200*1024]` 耗尽内部 RAM → `WebServer::begin()` 静默失败 → **ping 通但 HTTP 不通**
2. TJpgDec 输出大端序 vs TFT_eSPI 小端解释 → **整屏偏紫**

### ✅ M1 · IDF 工程骨架（2026-10-10 完成）

在 `firmware/esp32s3-edge/` 建立分层的 ESP-IDF 正式工程，
实现「收帧 → 解码 → 刷屏」，并加上状态上报与断线重连。

| 判据 | 实测 |
|---|---|
| `idf.py build` | exit 0，我方代码零 warning |
| 连续 100 帧 | **100/100 成功**，free_heap 无变化（无泄漏），未重启 |
| 刷屏耗时 | **127–130 ms/帧（≈7.7 FPS）**，优于 P0 的 4.7 FPS |
| 固件体积 | 853,536 B，app 分区占用 42% |

**未完成**：凭据 NVS 化、`proto/` 层 host 单测 —— 见固件 README §八。

> ⚠️ 本机 `source export.sh` 在 Git Bash 下**必然失败**（环境会重新注入 `MSYSTEM`
> 触发 IDF 的硬性拒绝）。可用通路是 `mcu-archive/.workbuddy/espidf.bat`。
> 详见固件 README §五。

### ⬜ M2 · 协议与设备管理（下一步）

把「能收图的设备」变成**有身份、有契约、有状态**的网络节点：
MQTT 主干 + `device_id` + 状态机 + 指数退避重连 + 离线队列。
设计见 [`Lingxin/iot/docs/05-deepening-design.md`](../../../../Lingxin/iot/docs/05-deepening-design.md)。

> 这次实测又碰到了同一件事：设备 IP 从 `192.168.137.134` 变成了 `192.168.137.157`，
> 旧地址彻底失效。**这正是 M2 要解决的问题**——bridge 目前只能靠手工改 IP。

**为什么接线表是地面真值**：仓库 [`pins.md`](../../pins.md) 记录的板载引脚，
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
cd firmware/esp32s3-edge
idf.py set-target esp32s3
idf.py build
idf.py -p COMx flash monitor
```

> ⚠️ `idf.py` **不在系统 PATH**，必须先执行上面的 `export.sh`。
> 另外 `C:\Users\lu\.espressif\` 下只有 `eim_gui`、**没有 tools**，别去那儿找工具链。

完整环境说明与**环境自检清单**见
[`Lingxin/iot/docs/02-environment.md`](../../../../Lingxin/iot/docs/02-environment.md)。

---

## 七、已知的坑（开工前先看一遍）

| 坑 | 后果 | 处理 |
|---|---|---|
| **静态大缓冲**（如 `jpegBuf[200*1024]`） | 内部 RAM 耗尽 → 服务起不来，且**编译不报错** | 改小缓冲或分配到 PSRAM；实测 200 KB → 64 KB 即恢复 |
| **RGB565 字节序** | 颜色整体错乱（深色背景显示为紫色） | `tft.setSwapBytes(true)`；TJpgDec 输出为大端序 |
| TFT `CS=10` 与 ES8388 I2S 的 `DO=10` **引脚冲突** | 加音频时屏与音频不能共存 | M3 加音频前先为 TFT 换 CS 引脚 |
| RGB565 帧缓冲 240×320×2 ≈ **150 KB** | 未启用 PSRAM 会花屏或重启 | 确认 `sdkconfig` 中 PSRAM 已开 |
| `ESP-IDF-v5.3.x/` 下的例程 vs 本机 **v5.4.4** | 打开旧工程触发配置迁移 | `rm sdkconfig && idf.py fullclean && idf.py set-target esp32s3` |
| SPILCD 驱动**没有图片显示函数** | 无法直接刷图 | M1 需自写 `spilcd_show_pic()`，约 40 行 |
| GPIO 7 / 16 / 18 被 TFT 占用 | 未来加摄像头时冲突 | 加摄像头需改用板载 SPI2 引脚组（12/11/13/21/40） |
| 设备掉线后**无恢复路径** | IP 一变 bridge 就永久失败 | M2 引入设备身份 + MQTT 重连 |

---

*最后更新：2026-10-10 ｜ 状态：P0 完成 · 端到端链路已验证 · 下一步 M1*
