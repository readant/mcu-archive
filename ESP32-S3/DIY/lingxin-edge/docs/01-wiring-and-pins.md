# 01 · 接线与引脚实测

> **本文件是后续所有固件开发的唯一引脚依据。**
> 仓库 `pins.md` 记录的是板载排针定义，而 `TFT_WiFi_Stream` 例程使用的是另一套杜邦线接法——
> 两套不一致，必须以**实机实测**为准，不靠推断。
>
> 状态：**P0 已完成（2026-10-09）**

---

## 一、TFT 接线实测

| TFT 丝印 | 板上 GPIO | 与例程假定是否一致 | 备注 |
|---|:--:|:--:|---|
| `DC` | **GPIO 7** | ✅ | |
| `SCK` / `SCL` | **GPIO 18** | ✅ | |
| `SDA` / `MOSI` | **GPIO 16** | ✅ | |
| `CS` | **GPIO 10** | ✅ | |
| `RES` / `RST` | 未接 | ✅ | `User_Setup.h` 中 `TFT_RST = -1` |
| `BLK` / `BL`（背光） | 未接（常亮） | ✅ | `TFT_BL = -1`，背光直接接 3.3V |
| `VCC` | 3V3 | — | |
| `GND` | GND | — | |

**屏幕型号**：ST7789，**240×320（竖屏）**，SPI 接口
**配置来源**：`Arduino/libraries/TFT_eSPI/User_Setup.h`（`ST7789_DRIVER`，`TFT_WIDTH 240`）
**验证方式**：例程跑通，且图像方向、尺寸、颜色均正确 → 配置与实际接线一致

---

## 二、与两套已知方案的对照

| 信号 | `pins.md` 板载记录 | `TFT_WiFi_Stream` 例程 | **本次实测** |
|---|---|---|---|
| DC | GPIO 40 | GPIO 7 | **GPIO 7** ← 用的是例程这套 |
| SCK | GPIO 12 | GPIO 18 | **GPIO 18** |
| MOSI / SDA | GPIO 11 | GPIO 16 | **GPIO 16** |
| CS | GPIO 21（`LCD_CS`） | GPIO 10 | **GPIO 10** |
| MISO | GPIO 13 | 未使用 | 未使用 |

> **对后续的影响**：GPIO 7、16、18 已被 TFT 占用。**未来加装摄像头时会与 DVP 的
> D3/D5/D7 冲突**，届时需改用板载 SPI2 那组引脚（12/11/13/21/40）。

---

## 三、网络环境

| 项 | 值 |
|---|---|
| 上网方式 | **电脑移动热点**（Windows 移动热点，默认 2.4G） |
| 频段 | 2.4 GHz ✅ |
| ESP32-S3 的 IP | **已固定为 `192.168.137.50`**（静态，2026-10-10 起） |
| 设备名 / MAC | `esp32s3-42DE98` / `14:c1:9f:42:de:98` |
| IP 是否稳定 | ✅ 稳定。此前 DHCP 会变（`.134` → `.157`），已改为静态 IP |

> **为什么改静态**：DHCP 租约会变，PC 端写死地址就会失效（实测已发生过一次）。
> 配置写在 `components/net/include/wifi_config.h`（gitignored）：
> `WIFI_USE_STATIC_IP / WIFI_STATIC_IP / WIFI_STATIC_NETMASK / WIFI_STATIC_GATEWAY`。
> 细节见固件 README §六。
>
> **局限**：静态地址绑在当前热点的网段（`192.168.137.0/24`）上，换热点可能要改。
> 彻底方案是设备身份 + 自动发现，属 M2。
>
> **凭据处理**：热点 SSID 与密码写在 `wifi_config.h`（已在 `.gitignore`），**不入库**。
> 不要把真实凭据写进本文件。

---

## 四、P0 基线结果

### 4.1 编译基线（2026-10-09）

| 项 | 结果 |
|---|---|
| 编译工具 | arduino-cli 1.5.1（Arduino IDE 自带） |
| 板型 FQBN | `esp32:esp32:esp32s3` |
| ESP32 core | 3.3.11 |
| 依赖库路径 | `ESP32-S3/Arduino/libraries/`（TFT_eSPI、TJpg_Decoder） |
| Flash 占用 | 961,245 字节（73%） |
| 静态内存占用 | 115,616 字节（35%），剩余 **212,064 字节** |
| 编译警告 | 无 |

### 4.2 功能基线

| 测试项 | 结果 | 备注 |
|---|---|---|
| 烧录 | ✅ | Hash of data verified |
| 屏幕显示 IP | ✅ | |
| 单张图片显示 | ✅ | |
| 连续推送 30 帧 | ✅ | 全部 HTTP 200 |
| **实测吞吐** | **4.7 FPS**（211 ms/帧） | PC 侧 HTTP 往返，含 ESP32 解码 + 刷屏 |
| 连续运行稳定性 | ✅ | 未见重启、花屏 |

### 4.3 显示正确性

| 检查项 | 结果 |
|---|---|
| 四角颜色位置 | ✅ 左上红 / 右上绿 / 左下蓝 / 右下黄 |
| 边框完整性 | ✅ 无裁切 |
| 中文显示 | ✅ 清晰无乱码 |
| 颜色还原 | ✅ 修复字节序后正常 |

### 4.4 M1 基线结果（2026-10-10，ESP-IDF 版）

| 项 | 值 |
|---|---|
| 工程 | `firmware/esp32s3-edge/`（IDF v5.4.4，5 个分层组件） |
| 固件体积 | `lingxin_edge.bin` **853,536 B**，app 分区占用 42% |
| 屏参数 | `spilcd_display_dir(0)` → **240×320 竖屏**（与 PC 卡片一致） |
| 连续 100 帧 | **100/100 HTTP 200**，free_heap 8,590,828 → 8,590,808（无泄漏） |
| 刷屏耗时 | **127–130 ms/帧（≈7.7 FPS）** |
| 重启 | 无（uptime 连续、`reconnects=0`） |
| 状态接口 | `GET /status` 返回 device/fw/online/ip/rssi/reconnects/uptime_s/free_heap/free_psram/frames/last_ms/min_ms/max_ms |

**引脚与 P0 完全一致**（DC=7 / CS=10 / SCLK=18 / MOSI=16）——中途换成 P0 的接线表，
说明这份实测表确实成了固件开发的唯一依据。

> ⚠️ 两个此前不知道的差异：
> 1. 板载 SPI2 那组（12/11/13/21/40）是官方 BSP 的默认值，**本项目不用**；
> 2. 官方 BSP 用 XL9555 控制屏电源与复位，本项目杜邦线接法无 RST、背光直连 3.3V，
>    已在 `spilcd.h` 用空宏去掉该依赖。

---

## 五、工具与环境记录

| 项 | 值 |
|---|---|
| 串口号 | **COM10** |
| 端口识别 | `Serial Port (USB)` / `ESP32 Family Device` |
| USB 转串口 | 板载 USB，无需额外驱动 |
| 驱动状态 | ✅ 正常 |
| Arduino IDE | `D:\APP\Arduino IDE` |
| 板型选择 | ESP32S3 Dev Module |
| Flash / PSRAM | 16 MB Flash / 8 MB PSRAM（按板载规格） |

---

## 六、踩坑记录（P0 实测暴露，均为"不实测发现不了"的问题）

### 坑 1：`jpegBuf[200*1024]` 导致 HTTP 服务起不来 ⭐

- **现象**：编译通过、WiFi 连上、`ping` 通（19/20 响应），**但 TCP 80 完全无响应**
- **排查**：编译期已警告 `Low memory available`；定位到 200 KB 静态数组占用 77% 内存
- **根因**：`WebServer::begin()` 申请 socket 失败，而 Arduino 的 `WebServer` **不报错**
- **修正**：`JPEG_BUF_SIZE` 200 KB → **64 KB**（240×320 JPEG 实测仅 15.3 KB）
- **效果**：静态内存 77% → 35%，剩余堆 72.8 KB → 212 KB，HTTP 立即恢复

### 坑 2：RGB565 字节序导致颜色错乱 ⭐

- **现象**：图像能显示、内容位置正确，但**整体变紫、伴随纵向条纹噪点**
- **排查**：深色背景 `(16,18,24)` 的 RGB565 值为 `0x1083`；字节交换后为 `0x8310`，
  还原成 `(128,48,128)` —— **正好是紫色**，与截图完全吻合
- **根因**：TJpgDec 输出的 RGB565 为**大端序**，TFT_eSPI 默认按**小端序**解释
- **修正**：`setup()` 中加入 `tft.setSwapBytes(true)`

### 坑 3：ARP 状态列不可靠，误判板子是否存在

- **现象**：ARP 表中板子条目的状态显示为"静态"，据此误判"这不是板子"
- **修正**：应看**设备名**（`esp32s3-42DE98`）而非状态列

### 坑 4：tjpgd 用 `buf == NULL` 表示"跳过"，解引用即崩溃（M1 新增）

- **现象**：每推一帧板子重启一次，`curl` 报 `10054 远程主机强迫关闭了一个现有的连接`
- **日志**：`Guru Meditation Error: Core 1 panic'ed (StoreProhibited)`，
  backtrace 经 `addr2line` 定位到 `lx_lcd.c:102` 的 `memcpy`
- **根因**：tjpgd 的输入回调会被以 `buf == NULL` 调用，表示"跳过 n 字节"
- **修正**：`buf == NULL` 时只推进游标、不做 memcpy

### 坑 5：LCD 的 SCLK / MOSI 不在 `spilcd.h` 里（M1 新增）

- **现象**：改了 CS/DC 却完全没反应
- **根因**：官方 BSP 的 CS/DC 在 `spilcd.h`，但 **SCLK/MOSI 由 SPI 总线决定**，
  定义在 `my_spi.h`（`SPI_SCLK_PIN` / `SPI_MOSI_PIN`）
- **修正**：两处都要改

---

*相关文档：[硬件侧 README](../README.md) ｜ [方案与架构](../../../../Lingxin/iot/docs/01-architecture.md)*
