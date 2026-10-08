# C-04 SmartConfig 一键配网 · 实例讲解

> 对照源码：`ESP-IDF-v5.3.x/02-扩展例程-IDF版/WiFi/04_WiFi_SmartConfig/main/main.c`
> 场景：做好的 ESP32 设备要交给别人用，你不可能把 WiFi 密码写死进代码——SmartConfig 让你用**手机 App 把密码"广播"给设备**。

## 一、现象

ESP32 进入"嗅探模式"，默默监听空中的 WiFi 数据包；你在手机上（正点原子/乐鑫的 EspTouch App）填入家里 WiFi 密码点发送；手机把密码编码进特定报文不断广播，ESP32 解析出来后**自动连上 WiFi 并打印密码**——全程不用串口、不用改代码。

## 二、最小可运行代码（ESP-IDF 框架）

```c
#include "esp_smartconfig.h"
#include "esp_wifi.h"

// SmartConfig 回调：配网过程的状态都从这里出来
static void sc_callback(smartconfig_status_t status, void *pdata) {
    switch (status) {
        case SC_STATUS_WAIT:        ESP_LOGI("sc", "等待手机广播"); break;
        case SC_STATUS_FIND_CHANNEL: ESP_LOGI("sc", "锁定信道");     break;
        case SC_STATUS_GETTING_SSID_PSWD:
            ESP_LOGI("sc", "正在解析 SSID/密码"); break;
        case SC_STATUS_LINK: {      // 解析成功！
            wifi_config_t *cfg = (wifi_config_t *)pdata;
            ESP_LOGI("sc", "ssid=%s pass=%s", cfg->sta.ssid, cfg->sta.password);
            esp_wifi_disconnect();
            esp_wifi_set_config(WIFI_IF_STA, cfg);  // 用解析到的账号连网
            esp_wifi_connect();
            break;
        }
        case SC_STATUS_LINK_OVER:    // 配网完成
            esp_smartconfig_stop();  // 收工，关闭嗅探
            break;
    }
}

void app_main(void) {
    nvs_flash_init();
    esp_netif_init();
    esp_event_loop_create_default();
    esp_wifi_init(&WIFI_INIT_CONFIG_DEFAULT());
    esp_wifi_set_mode(WIFI_MODE_STA);
    esp_wifi_start();

    // ① 注册 SmartConfig 事件回调
    esp_event_handler_register(SC_EVENT, ESP_EVENT_ANY_ID, sc_callback, NULL);
    // ② 选协议类型（手机 App 要对应选 EspTouch / EspTouch v2）
    esp_smartconfig_set_type(SC_TYPE_ESPTOUCH);
    // ③ 启动配网
    smartconfig_start_config_t cfg = SMARTCONFIG_START_CONFIG_DEFAULT();
    esp_smartconfig_start(&cfg);
}
```

## 三、原理

1. **手机不连 ESP32，而是"往空气里撒密码"**：SmartConfig 利用了 WiFi 的物理层——手机连着路由器，把 SSID/密码按一定规则编码成**UDP 广播包的长度/发送时序**，ESP32 处于混杂监听模式，从包的特征里反推出密码。所以 ESP32 一开始根本不需要知道密码。
2. **状态机驱动**：`sc_callback` 把配网拆成 wait → find_channel → getting → link → link_over 五个阶段。真正有用的只有 `SC_STATUS_LINK`——拿到 `wifi_config_t` 那一刻，把密码存进 NVS（通过 `esp_wifi_set_config`），下次上电自动连，不用再配。
3. **`SC_TYPE_ESPTOUCH` vs `SC_TYPE_ESPTOUCH_V2`**：v2 加密更安全、抗干扰更好，但手机 App 必须选对应模式，否则解析失败。新项目优先 v2。
4. **用完即关**：`SC_STATUS_LINK_OVER` 里 `esp_smartconfig_stop()`，否则 ESP32 一直嗅探耗电。

## 四、改动实验

1. **配网后持久化**：在 `SC_STATUS_LINK` 里把 `cfg` 写 NVS，重启后直接 `esp_wifi_connect()` 跳过配网——做出"首次配网、之后自动连"的产品逻辑。
2. **换 v2 协议**：`esp_smartconfig_set_type(SC_TYPE_ESPTOUCH_V2)`，手机 App 同步选 v2，对比抗干扰差异。
3. **配网超时兜底**：启动一个定时器，30 秒没到 `LINK`，提示用户检查手机与 ESP32 是否在同一路由器下（SmartConfig 要求手机和 ESP32 连同一个 AP）。
4. **配合按键触发**：平时直接连已存 WiFi，长按某个键才进入 SmartConfig 模式——避免每次上电都嗅探。

## 五、API 速查

| 函数 | 作用 |
|---|---|
| `esp_smartconfig_set_type(SC_TYPE_ESPTOUCH[_V2])` | 选配网协议 |
| `smartconfig_start_config_t cfg = SMARTCONFIG_START_CONFIG_DEFAULT()` | 默认配置 |
| `esp_smartconfig_start(&cfg)` | 启动嗅探配网 |
| `esp_smartconfig_stop()` | 停止配网 |
| `esp_event_handler_register(SC_EVENT, ...)` | 注册状态回调 |
| `SC_STATUS_LINK` | 回调里解析出 SSID/密码的阶段 |

> 坑①：手机必须和 ESP32 连**同一个路由器**，且最好 2.4GHz（ESP32 不支持 5GHz）。
> 坑②：App 协议类型要和代码 `set_type` 一致，否则永远 `GETTING` 不下去。
> 坑③：路由器开了"AP 隔离/客户端隔离"会拦广播，配网必失败，先关掉再试。
