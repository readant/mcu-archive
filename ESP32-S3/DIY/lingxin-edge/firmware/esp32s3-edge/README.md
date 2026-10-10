# esp32s3-edge · Lingxin Edge 固件

> ESP-IDF 正式工程。把 PC 端渲染好的 240×320 识别卡片解码后刷到板载 ST7789 屏上。
> 对应路线图 **M1 · IDF 工程骨架**（见 `Lingxin/iot/docs/03-roadmap.md`）。

---

## 一、这个工程做了什么

| 能力 | 实现位置 |
|---|---|
| SPI 总线 + ST7789 面板初始化 | `components/bsp/`（MYSPI + SPILCD） |
| 位图显示（原版 BSP 缺失） | `components/bsp/SPILCD/spilcd.c::spilcd_show_pic()` |
| JPEG 解码（ROM tjpgd） | `components/jpeg/`（Espressif 官方 esp_jpg_decode） |
| JPEG → RGB565 流式刷屏 | `components/ui/lx_lcd.c` |
| WiFi STA + 指数退避重连 | `components/net/lx_wifi.c` |
| HTTP 服务（引导通道） | `components/app/lx_http.c` |

---

## 二、目录结构

```
esp32s3-edge/
├── CMakeLists.txt
├── partitions.csv          # factory 约 1.9 MB，为后续 OTA 留空间
├── sdkconfig.defaults      # 板级参数取自官方 camera 例程的 sdkconfig
├── main/main.c             # 启动顺序：NVS → 显示 → WiFi → HTTP
└── components/
    ├── bsp/                # 板级支持（复制自 01-基础例程-camera，引脚已按实测修改）
    │   ├── MYSPI/          # SPI 总线（SCLK/MOSI 在这里决定！）
    │   └── SPILCD/         # ST7789 驱动 + 新增 spilcd_show_pic
    ├── jpeg/               # ROM tjpgd 的封装（不编译 tjpgd.c）
    ├── ui/                 # 显示层：JPEG 流式解码刷屏
    ├── net/                # 网络层：WiFi + 重连
    └── app/                # 应用层：HTTP 端点
```

---

## 三、四个关键设计取舍

### 1. 不做整帧缓冲，改逐条带流式刷屏

原计划是「分配 240×320×2 ≈ 150 KB 帧缓冲 → 一次刷屏」，**已放弃**。

原因：ESP32-S3 的 ROM tjpgd 按 16×16 的 MCU 矩形回调，16 行正好是一条带。
于是每次只分配 `240 × 16 × 2 ≈ 7.7 KB`，解完一带刷一带。

收益：**省下约 150 KB**，且不必依赖 PSRAM 做 SPI DMA（省掉一类不确定性）。

### 2. 不做通用 multipart 解析

设备**只接收一种负载**：一张 JPEG。所以直接在请求体里定位 `FFD8`(SOI) / `FFD9`(EOI)，
取中间字节流解码。通用解析器要处理任意字段与编码，代码量和出错面都大得多，
而本项目不存在第二种负载。

> 若将来支持多字段（如 `word_id` + 图片），再换成解析器，并同步更新注释。

### 3. 引脚按实测修改，不照抄官方 BSP

官方 BSP 走板载排针（CS=21 / DC=40，SCLK=12 / MOSI=11），本项目 TFT 是**杜邦线接法**。

| 信号 | 官方 BSP | **本项目（实测）** | 改在哪 |
|---|:--:|:--:|---|
| DC | 40 | **7** | `bsp/SPILCD/spilcd.h` |
| CS | 21 | **10** | `bsp/SPILCD/spilcd.h` |
| SCLK | 12 | **18** | `bsp/MYSPI/my_spi.h` |
| MOSI | 11 | **16** | `bsp/MYSPI/my_spi.h` |

> ⚠️ **易错点**：LCD 的 SCLK / MOSI 由 **SPI 总线**决定，不是由 `spilcd.h` 决定。
> 只改 CS / DC 而忘了改 `my_spi.h`，屏幕会完全没反应。

同时把 `LCD_PWR` / `LCD_RST` 改成空宏，去掉了对 XL9555 的依赖
（本接法无 RST，背光直连 3.3V）。将来若改用板载排针，把这两个宏改回 `xl9555_pin_write` 即可。

### 4. 字节序：**不要**手工交换

面板配置为 `LCD_RGB_DATA_ENDIAN_BIG`，`esp_lcd` 驱动层已完成字节交换，
因此 `spilcd_show_pic()` 必须接收**原生小端** RGB565。

> 在这里再手工交换一次，就会出现"整屏偏紫"——那正是 P0 阶段踩过的坑（见接线表 §六）。
> 官方 camera 例程直接把 `fb->buf` 交给 `draw_bitmap` 也是同一约定。

---

## 四、HTTP 端点

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 设备信息页 |
| GET | `/status` | JSON 状态：`device / fw / online / ip / rssi / reconnects / uptime_s / free_heap / free_psram / frames / last_ms / min_ms / max_ms` |
| GET | `/health` | 存活探测 |
| POST | `/frame` | 接收 JPEG 卡片并刷屏（`multipart/form-data`，字段名 `upload`） |

`/status` 是 M2「设备可观测」的起点——它让系统第一次能回答
「这台设备是谁、在线多久、收了多少帧、每帧花了多久」。

---

## 五、构建与烧录

```bash
# 本机路径（见 Lingxin/iot/docs/02-environment.md）
#   IDF 框架   D:\APP\Espressif\frameworks\esp-idf-v5.4.4
#   工具链根   D:\APP\Espressif
#   Python     D:\APP\Espressif\python_env\idf5.4_py3.11_env
```

**⚠️ Git Bash 下 `source export.sh` 会失败。** 原因是环境会向子进程重新注入 `MSYSTEM`，
而 ESP-IDF 的 `idf_tools.py` 一旦检测到 `MSYSTEM` 就直接 `fatal()`。

可用的一条通路（本项目即用此法构建）：

```bash
cmd //c "mcu-archive\.workbuddy\espidf.bat" build            # 编译
cmd //c "mcu-archive\.workbuddy\espidf.bat" -p COM10 flash   # 烧录
cmd //c "mcu-archive\.workbuddy\espidf.bat" -p COM10 monitor # 看串口
```

该批处理做的事情就是：清空 `MSYSTEM` → 设置 `IDF_PATH` / `IDF_PYTHON_ENV_PATH` 与
工具链 `PATH` → 原地调用 `idf.py`。参数原样透传。

---

## 六、凭据与网络配置

WiFi 凭据放在 `components/net/include/wifi_config.h`（**已 gitignore，永不入库**）。
模板见同目录 `wifi_config.example.h`。

### 固定 IP

**问题**：DHCP 租约会变。实测同一个热点上，设备地址从 `192.168.137.134` 变成了
`192.168.137.157` —— PC 端写死的地址直接失效，bridge 只能靠手工改 IP。

**做法**：在 `wifi_config.h` 里打开静态 IP（默认用 DHCP，不定义即不变）：

```c
#define WIFI_USE_STATIC_IP      1
#define WIFI_STATIC_IP          "192.168.137.50"
#define WIFI_STATIC_NETMASK     "255.255.255.0"
#define WIFI_STATIC_GATEWAY     "192.168.137.1"
```

实现要点（都在 `net/lx_wifi.c`）：

- 建 netif 后**必须先 `esp_netif_dhcpc_stop()`**，否则静态地址会被 DHCP 结果覆盖；
- `WIFI_EVENT_STA_CONNECTED` 里主动置位：静态模式下没有 DCHP 交互，
  **不能只依赖 `GOT_IP` 事件**（实测该事件其实也会到，但两条路径都留，避免时序差异）。

实测启动日志：

```
I lx_wifi: 已配置静态 IP 192.168.137.50 / 255.255.255.0，网关 192.168.137.1
I lx_wifi: 静态 IP 生效: 192.168.137.50
I lx_wifi: 拿到 IP: 192.168.137.50
```

**取舍**：固定 IP 立刻见效、零依赖，但它绑在**当前热点的网段**上
（Windows 移动热点默认 `192.168.137.0/24`）。换热点可能要改。
更彻底的做法是设备身份 + 自动发现（mDNS / UDP 广播 / MQTT 注册），属于 **M2**——
见 [05 · 系统深化设计 §3.2](../../../../../Lingxin/iot/docs/05-deepening-design.md)。

> 选地址时避开网关（`.1`）与其他设备。Windows ICS 的 DHCP 在分配前会做冲突探测，
> 所以只要该地址当下没人用，风险很低。

### 后续

凭据目前仍是编译期常量。下一版改为「首次启动写入 **NVS**，之后从 NVS 读」，
配合 M2 的配置下发接口实现在线改配 —— 那时改 WiFi 就不用重新烧录了。

---

## 七、与 P0（Arduino 基线）的对照

| 项 | P0 · Arduino | M1 · ESP-IDF |
|---|---|---|
| 刷屏方式 | TJpgDec 回调 + TFT_eSPI | ROM tjpgd 回调 + esp_lcd |
| 字节序 | 手工 `setSwapBytes(true)` | **驱动层处理，不手工交换** |
| JPEG 缓冲 | 64 KB 静态数组 | 7.7 KB 条带（动态分配） |
| 凭据 | `wifi_config.h` | 同左 |
| 断线恢复 | 无 | ✅ 指数退避重连 |
| 设备状态 | 无 | ✅ `GET /status` |
| 工程结构 | 单个 .ino | 5 个分层组件 |

## 八、M1 验收结果（2026-10-10 实测）

| 判据 | 结果 |
|---|---|
| `idf.py build` 无 error | ✅ exit 0；我方代码（bsp/ui/net/app/main）**零 warning** |
| 与本仓库 P0（Arduino）显示效果一致 | ✅ 同一张 240×320 卡片，`frames` 正常累加（颜色请目视复核） |
| 连续推送 100 帧不重启、无内存泄漏 | ✅ **100/100 成功**；free_heap 8,590,828 → 8,590,808（差 20 B，噪声级） |
| 刷屏耗时 | **127–130 ms/帧**（≈ 7.7 FPS），比 P0 的 4.7 FPS 更快 |
| 配置不再编译期硬编码 | ⬜ **未完成** —— 凭据仍是编译期常量，NVS 化见 §六 |
| `proto/` 层 host 单测 | ⬜ **未完成** —— proto 组件尚未建立，属 M2 范围 |

固件体积：`lingxin_edge.bin` **853,536 字节**，app 分区（1.9 MB）占用 42%。

### 实测暴露的一个坑（已修）

`jpg_reader` 里对 NULL 解引用导致 `StoreProhibited` 崩溃重启。原因：
**tjpgd 用 `buf == NULL` 回调输入函数来表示"跳过 n 字节"**，此时不能 memcpy，只能推进游标。
现象是每推一帧板子就重启一次，且 HTTP 连接被重置（curl 报 10054）。
该处理已写进 `lx_lcd.c` 注释，勿删。

### 待优化

刷屏 130 ms 中，实测每 **7.7 KB 条带约 6.5 ms**，而 SPI 60 MHz 传输只要约 1 ms
—— 多出来的时间花在「每带等一次刷新完成」的同步上。改成**双缓冲流水**预计可降到 40 ms 量级。
卡片场景不需要那么快，暂不优化。

