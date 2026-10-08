# C-02 WiFi STA 连接 · 实例讲解

> 对照源码：`ESP-IDF-v5.3.x/02-扩展例程-IDF版/WiFi/02_WiFi_STA/main/main.c`
> STA = Station，即 ESP32 作为"客户端"连到你家的路由器。

## 一、现象

上电后串口依次打印：`WIFI_EVENT_STA_START` → 开始 `esp_wifi_connect()` → `WIFI_EVENT_STA_CONNECTED` → 拿到 IP `IP_EVENT_STA_GOT_IP`（打印出 `ip:192.168.x.x`）。从此 ESP32 正式入网，可以 ping 通、可以访问互联网。

## 二、最小可运行代码（ESP-IDF 框架）

```c
#include "esp_wifi.h"
#include "esp_event.h"
#include "nvs_flash.h"

#define WIFI_SSID      "你的WiFi名"
#define WIFI_PASS      "你的密码"

// 事件回调：WiFi/网络的所有状态变化都从这里通知你
static void wifi_event_handler(void* arg, esp_event_base_t base,
                               int32_t id, void* data) {
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();                         // 启动后主动去连
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        esp_wifi_connect();                         // 掉了自动重连
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t* evt = (ip_event_got_ip_t*)data;
        ESP_LOGI("wifi", "got ip: " IPSTR, IP2STR(&evt->ip_info.ip));  // 拿到 IP
    }
}

void app_main(void) {
    nvs_flash_init();                              // WiFi 配置存在 NVS，必须先初始化
    esp_netif_init();                              // 网络接口抽象层
    esp_event_loop_create_default();               // 默认事件循环

    esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, &wifi_event_handler, NULL);
    esp_event_handler_register(IP_EVENT,  IP_EVENT_STA_GOT_IP, &wifi_event_handler, NULL);

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    esp_wifi_init(&cfg);                          // 初始化 WiFi 驱动
    esp_wifi_set_mode(WIFI_MODE_STA);              // 设为站点模式

    wifi_config_t sta = {
        .sta = { .ssid = WIFI_SSID, .password = WIFI_PASS, .threshold.authmode = WIFI_AUTH_WPA2_PSK }
    };
    esp_wifi_set_config(WIFI_IF_STA, &sta);
    esp_wifi_start();                              // 启动，触发 STA_START 事件
}
```

## 三、原理

1. **事件驱动模型**：ESP-IDF 的 WiFi 不是"调一个函数等返回"，而是"注册回调 + 状态机"。`esp_wifi_start()` 只是点火，真正的"连上/掉线/拿到IP"都通过 `wifi_event_handler` 异步通知你。这是 ESP32 网络代码的灵魂，务必习惯。
2. **NVS 是前提**：WiFi 配过一次后，ESP32 会把 SSID/密码存进 NVS（类似硬盘）。所以 `nvs_flash_init()` 必须在最前面，否则 `esp_wifi_init` 会报奇怪的错。
3. **三层初始化顺序**：`nvs_flash_init` → `esp_netif_init`（让你能用 `esp_netif_get_ip` 这类接口）→ `esp_event_loop_create_default` → 注册 handler → `esp_wifi_init/set_mode/set_config/start`。
4. **自动重连**：在 `DISCONNECTED` 事件里再调 `esp_wifi_connect()`，实现断线自愈——真实项目都这么写。

## 四、改动实验

1. **加连接超时提示**：在 `app_main` 里 `xEventGroupWaitBits`（接 B-04）等 `GOT_IP` 事件，15 秒没拿到就 `ESP_LOGE` 提示密码错/信号弱。
2. **扫周围 WiFi**：调 `esp_wifi_scan_start`，遍历 `wifi_ap_record_t` 列表打印 SSID 和 RSSI——用 WiFi/01_WiFi_SCAN 例程做对照。
3. **改 AP 模式**：把 `WIFI_MODE_STA` 换成 `WIFI_MODE_AP`，自己变成热点，手机连进来——对照 WiFi/03_WiFi_AP。
4. **省电**：`esp_wifi_set_ps(WIFI_PS_MAX_MODEM)` 开 modem 休眠，电池供电必备。

## 五、API 速查

| 函数 | 作用 |
|---|---|
| `nvs_flash_init()` | 初始化非易失存储（WiFi 前置） |
| `esp_netif_init()` / `esp_event_loop_create_default()` | 网络抽象 + 事件循环 |
| `esp_event_handler_register(base, id, cb, arg)` | 注册事件回调 |
| `esp_wifi_init(&cfg)` / `esp_wifi_set_mode(WIFI_MODE_STA)` | 初始化 + 设模式 |
| `esp_wifi_set_config(WIFI_IF_STA, &sta)` | 写入 SSID/密码 |
| `esp_wifi_start()` / `esp_wifi_connect()` | 启动 / 连接 |
| `IP_EVENT_STA_GOT_IP` | 拿到 IP 的事件 ID |

> 坑①：`authmode` 别设太高，老路由器只支持 WPA，设成 WPA2 会连不上。
> 坑②：中文 SSID 在某些例程里编码有坑，先用纯英文 SSID 调通再换。
> 坑③：改完 SSID 一定要先 `nvs_flash_erase()` 清掉旧配置，否则 ESP32 还连上次那个。
