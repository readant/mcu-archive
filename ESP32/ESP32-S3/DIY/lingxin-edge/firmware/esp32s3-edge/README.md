# esp32s3-edge · Lingxin Edge 固件

> ESP-IDF 正式工程。把 PC 端渲染好的 240×320 识别卡片解码后刷到板载 ST7789 屏上，
> 并作为 MQTT 网络节点上报状态、接收命令。
> 已完成路线图 **M1 · IDF 工程骨架** 与 **M2 · 协议与设备管理**
> （见 `Lingxin/iot/docs/03-roadmap.md`、协议契约见 `06-protocol.md`）。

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
| **协议层**：信封编解码 + 主题（与 PC 侧同契约） | `components/proto/lx_proto.c` |
| **设备身份**：eFuse MAC → chip_id；device_id 存 NVS | `components/net/lx_identity.c` |
| **MQTT 客户端**：重连后重订阅 + 遗嘱 LWT | `components/net/lx_mqtt.c` |
| **状态机**：BOOT→…→OFFLINE | `components/net/lx_state.c` |
| **业务编排**：引导注册 / 换身份 / 心跳 / 事件消费 | `components/app/lx_app.c` |

---

## 二、目录结构

```
esp32s3-edge/
├── CMakeLists.txt
├── partitions.csv          # factory 约 1.9 MB，为后续 OTA 留空间
├── sdkconfig.defaults      # 板级参数取自官方 camera 例程的 sdkconfig
├── main/main.c             # 启动顺序：NVS → 显示 → WiFi → 身份+MQTT → HTTP
└── components/
    ├── bsp/                # 板级支持（复制自 01-基础例程-camera，引脚已按实测修改）
    │   ├── MYSPI/          # SPI 总线（SCLK/MOSI 在这里决定！）
    │   └── SPILCD/         # ST7789 驱动 + 新增 spilcd_show_pic
    ├── jpeg/               # ROM tjpgd 的封装（不编译 tjpgd.c）
    ├── ui/                 # 显示层：JPEG 流式解码刷屏
    ├── proto/              # 协议层：信封 / 主题（PC 侧 Python 的同契约实现）
    ├── net/                # 网络层：WiFi + 身份 + 状态机 + MQTT
    └── app/                # 应用层：业务编排 + HTTP 端点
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
| GET | `/status` | JSON 状态（见下） |
| GET | `/health` | 存活探测 |
| POST | `/frame` | 接收 JPEG 卡片并刷屏（`multipart/form-data`，字段名 `upload`） |

`/status` 的字段分三组：

- **身份**：`device`（device_id，未注册时为空）、`chip_id`、`fw`、`registered`
- **连接**：`state`（状态机）、`online`、`ip`、`rssi`、`reconnects`、`uptime_s`
- **资源与业务**：`free_heap`、`free_psram`、`frames`、`last_ms` / `min_ms` / `max_ms`、
  `mqtt_connected` / `mqtt_connects` / `mqtt_rx` / `mqtt_bad` / `sign_events`

它让系统第一次能回答「**这台设备是谁、在线多久、收了多少帧、出过什么错**」
——这正是 M2「可观测」的落点。其中 `mqtt_bad` 专门统计**被拒收的消息数**
（版本不兼容或结构非法），灰度演进时靠它观察旧设备存量。

> 卡片刷屏后本页无关，但屏幕顶部的**状态条会被卡片覆盖**，
> 因此 `POST /frame` 成功后固件会主动重绘一次状态条。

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

> **M2 的进展**：设备身份（`chip_id` / `device_id`）已落地，
> 设备不再"只是某个 IP"，服务端能持续识别同一台设备（见 §九）。
> 但 `device_id` 目前**只解决"是谁"，不解决"在哪"** ——
> PC 端仍靠固定 IP 找设备。用 mDNS / UDP 广播做地址自动发现仍未做，
> 属后续可选项（MQTT 心跳不带 IP 定位语义）。

> 选地址时避开网关（`.1`）与其他设备。Windows ICS 的 DHCP 在分配前会做冲突探测，
> 所以只要该地址当下没人用，风险很低。

### 后续

**已解决**：设备身份 `device_id` 已走「服务端分配 → 写入 NVS → 重启复用」，
不再需要重新烧录。

**未解决**：**WiFi 凭据**仍是编译期常量（`wifi_config.h`）。
下一版做法是「首次启动写入 NVS，之后从 NVS 读」，配合 `cmd.config` 在线改配 ——
那时改 WiFi 就不用重新烧录了。
（注意：设备身份与 WiFi 凭据是两回事，**前者是身份，后者是入网凭证**，别混淆。）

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

---

## 九、M2 验收结果（2026-10-10 实测）

**目标**：把「能收图的设备」变成有身份、有契约、有状态的网络节点。

### 启动流程（实测串口日志）

```
I (1287) lx_identity: chip_id = 14c19f42de98        ← 由 eFuse MAC 派生，硬件唯一
I (2099) lx_identity: 载入 device_id = lx-display-01 ← 重启后从 NVS 复用身份
I (2101) lx_state:    BOOT → CONNECTING
I (2113) lx_mqtt:     MQTT 客户端已启动 → mqtt://192.168.137.1:1884 (lwt=on)
I (2219) lx_mqtt:     已连接 broker（第 1 次）
I (2221) lx_mqtt:     已订阅 lingxin/event/sign (qos=1)
I (2223) lx_mqtt:     已订阅 lingxin/cmd/lx-display-01/+ (qos=1)
I (2223) lx_state:    CONNECTING → ONLINE
I (7227) lx_app:      识别事件 #1: word=你好 word_id=1 conf=0.90
```

**首次上电**走的是另一条路径：以 `chip_id` 建立**引导连接** → 发 `device.register` →
收到 `cmd.config` 回执拿到 `device_id` → **换身份重连**。
为什么必须重连：`client_id` 与遗嘱主题都只能在**连接建立时**指定。
（实测首次注册确实分配到了 `lx-display-01` 并写入 NVS。）

| 判据 | 结果 |
|---|---|
| 编译 | 零 error；固件 **1,006,704 B**，app 分区占用 50% |
| 设备身份 | ✅ 首次注册分配 `lx-display-01` 写入 NVS；重启复用同一 ID |
| 状态机 | ✅ `BOOT → CONNECTING → ONLINE` 自动流转，屏顶状态条同步变色 |
| 事件消费 | ✅ 收到广播识别事件 55 条，`mqtt_rx=55`、`mqtt_bad=0` |
| 遗嘱 LWT | ✅ 硬复位 → broker 代发 `OFFLINE`，服务端即时记录；重上电自动回 `ONLINE` |
| 结构化状态 | ✅ `GET /status` 可回答「是谁 / 在线多久 / 收了多少帧 / 出过什么错」 |
| **离线队列** | ⬜ **未实现** —— 断网期间的识别事件会丢失（遗留项） |
| **设备侧去重** | ⬜ **未实现** —— M3 音频播报前必须补，否则 QoS 1 重投会重复播报 |

### ⚠️ 本阶段踩到的坑（都已写进代码注释）

1. **重连后订阅丢失**。订阅绑定在 MQTT **会话**上，clean session 时每次重连都是新会话。
   只在启动时订阅一次 → 设备重连后**静默收不到任何消息，且没有任何报错**。
   修法：把订阅动作放进 `MQTT_EVENT_CONNECTED` 回调。
2. **不能在 MQTT 回调里重启客户端**。回调跑在 MQTT 任务上下文，在其中 `stop/destroy` 会自锁。
   修法：回调只置标志 + `xTaskNotifyGive`，由 app 任务执行真正的重连。
3. **一台 PC 上出现了两个 broker**。winget 装的 Mosquitto 会注册 Windows 服务占 1883
   且只监听回环；Windows 允许 `0.0.0.0:1883` 与 `127.0.0.1:1883` 并存，
   于是 PC 脚本与设备各连一个，**双方日志都显示"正常"却永远不通**。
   规避：本项目 broker 用 **1884**。
4. **`/*` 出现在 C 注释里会被当成嵌套注释**（`-Werror=comment` 直接编译失败）。
   写 `cmd/*` 这类主题通配时要改成 `cmd/<action>`。

