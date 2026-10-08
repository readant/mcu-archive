# 实例讲解 · MQTT 上云（阶段 C）

> 这是 ESP32-S3 最有"物联网感"的一步：让板子连上 WiFi，再把数据发到云端 broker，手机/服务器随时能收。
> 本篇用**公共免费 broker**（无需阿里云账号）让你 5 分钟跑通；最后说明怎么换成阿里云。
> 配套例程：[08_WiFi_MQTT_ALIYUN](../../ESP-IDF-v5.3.x/02-扩展例程-IDF版/WiFi/08_WiFi_MQTT_ALIYUN)
> 配套笔记：[55-MQTT连接阿里云](../笔记/正点原子ESP32-S3-IDF教程笔记/C-WiFi与网络/44-55-USB与网络通信/55-MQTT连接阿里云.md)

---

## 1. 现象

上电后：
1. 串口先打印 WiFi 连接过程，拿到 IP 地址；
2. 接着打印 `MQTT_EVENT_CONNECTED`（已连上 broker）；
3. 连上瞬间，ESP32 **自动向 `mcu/archive/hello` 主题发布一条 `"hello from ESP32-S3"`**；
4. 同时订阅了 `mcu/archive/cmd`，你在电脑/手机上往这个主题发消息，串口会打印 `收到 [...] : ...`。

你不需要任何云账号，用 [MQTTX](https://mqttx.app) 或浏览器 MQTT 客户端就能和板子对话。

---

## 2. 最小可运行代码（公共 broker 版）

```c
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_event.h"
#include "esp_log.h"
#include "mqtt_client.h"
#include "nvs_flash.h"
#include "wifi_init.h"        // 见下方「前置：先连 WiFi」

static const char *TAG = "MQTT_DEMO";

/* MQTT 事件回调：连接成功/收到数据 都在这里处理（事件驱动，不阻塞） */
static void mqtt_event_handler(void *handler_args, esp_event_base_t base,
                               int32_t event_id, void *event_data)
{
    esp_mqtt_event_handle_t event = event_data;
    esp_mqtt_client_handle_t client = event->client;

    switch ((esp_mqtt_event_id_t)event_id) {
        case MQTT_EVENT_CONNECTED:
            ESP_LOGI(TAG, "已连接 broker");
            /* 连上即发一条 */
            esp_mqtt_client_publish(client, "mcu/archive/hello",
                                    "hello from ESP32-S3", 0, 1, 0);
            /* 同时订阅下行主题 */
            esp_mqtt_client_subscribe(client, "mcu/archive/cmd", 0);
            break;
        case MQTT_EVENT_DATA:
            ESP_LOGI(TAG, "收到 [%.*s] : %.*s",
                     event->topic_len, event->topic,
                     event->data_len,  event->data);
            break;
        default: break;
    }
}

void mqtt_app_start(void)
{
    esp_mqtt_client_config_t mqtt_cfg = {
        .broker.address.hostname = "broker.emqx.io",   // 公共免费 broker
        .broker.address.port     = 1883,               // 明文 TCP 端口
        .broker.address.transport = MQTT_TRANSPORT_OVER_TCP,
        /* 公共 broker 无需账号；阿里云版在此加 .credentials.client_id/username/password */
    };
    esp_mqtt_client_handle_t client = esp_mqtt_client_init(&mqtt_cfg);
    esp_mqtt_client_register_event(client, ESP_EVENT_ANY_ID, mqtt_event_handler, NULL);
    esp_mqtt_client_start(client);
}

void app_main(void)
{
    nvs_flash_init();
    wifi_init_sta();        // ① 必须先连上 WiFi（见阶段 C WiFi 部分）
    mqtt_app_start();       // ② 再启动 MQTT
}
```

> IDF v5.3 的 `esp_mqtt_client_config_t` 用 **`.broker.address.*`** 和 **`.credentials.*`** 嵌套结构，
> 老教程里的 `.host` / `.client_id` 平铺写法已废弃。

### 前置：先连 WiFi（`wifi_init_sta`）
MQTT 跑在 TCP/IP 之上，必须先在 `app_main` 里 `wifi_init_sta()` 拿到 IP。WiFi 的初始化套路固定：
`nvs_flash_init()` → `esp_netif_init()` → `esp_event_loop_create_default()` → `esp_wifi_init()` →
`esp_wifi_set_mode(WIFI_MODE_STA)` → `esp_wifi_start()`，连上后由事件 `IP_EVENT_STA_GOT_IP` 通知。
具体看仓库 `48-WiFi扫描` / `49-WiFi路由` 笔记。

---

## 3. 原理

### 3.1 发布 / 订阅 解耦
MQTT 是**发布—订阅**模型，不是"板子直接连服务器"的点对点。中间有个 **broker**（消息代理）。
- 板子**发布**到主题 `mcu/archive/hello`（像往一个邮箱投信）；
- 任何人**订阅**同一主题，就能收到这封信。
- 发布者和订阅者**互不认识、不需要同时在线**——broker 负责转发。这就是物联网设备能"随时上报、随时被控制"的原理。

### 3.2 主题（Topic）是层级字符串
`mcu/archive/hello` 用 `/` 分层，支持通配符订阅（`mcu/#` 收所有子主题）。**设计好主题树**是物联网项目的关键。

### 3.3 QoS（服务质量）
`esp_mqtt_client_publish(..., qos)` 第 4 参数：
- `0` 最多一次（ fire and forget，可能丢）；
- `1` 至少一次（可能重复）；
- `2` 恰好一次（最可靠，最重）。
本例用 `1`，保证上报不丢。

### 3.4 事件驱动，绝不阻塞
注意代码里**没有 `while` 等"连上没"**。连接成功、收到数据都是**事件**，由 `mqtt_event_handler` 异步处理。
这正是 FreeRTOS（阶段 B）的价值：网络这种"慢且不确定"的事，必须异步处理，不能卡住主循环。

---

## 4. 改动实验

| # | 改什么 | 预期现象 | 验证的知识点 |
| - | :--- | :--- | :--- |
| ① | 把 `publish` 主题改成 `mcu/archive/hello`，用 MQTTX 订阅 `mcu/#` | 客户端实时收到板子消息 | 发布/订阅解耦 |
| ② | MQTTX 向 `mcu/archive/cmd` 发 `"on"` | 串口打印 `收到 [mcu/archive/cmd] : on` | 下行控制链路 |
| ③ | 改 `port` `1883` → `8883`，并配 TLS 证书 | 走加密通道（需 broker 支持） | 传输安全 |
| ④ | 把 `broker.emqx.io` 换成阿里云三元组地址 + `client_id/username/password` | 数据进阿里云物联网平台 | 对接云平台 |

> 阿里云连接：在 `esp_mqtt_client_config_t` 的 `.credentials` 里填设备三元组算出的
> `client_id` / `username` / `password`，`hostname` 用 `*.iot-as-mqtt.cn-shanghai.aliyuncs.com`。
> 具体算法见仓库 `55-MQTT连接阿里云` 笔记。

---

## 5. API 速查

| 函数 / 结构 | 作用 |
| :--- | :--- |
| `esp_mqtt_client_config_t` | 客户端配置（`.broker.address` / `.credentials`） |
| `esp_mqtt_client_init(&cfg)` | 创建客户端句柄 |
| `esp_mqtt_client_register_event(client, id, cb, arg)` | 注册事件回调 |
| `esp_mqtt_client_start(client)` | 启动连接 |
| `esp_mqtt_client_publish(client, topic, data, len, qos, retain)` | 发布消息 |
| `esp_mqtt_client_subscribe(client, topic, qos)` | 订阅主题 |
| `MQTT_EVENT_CONNECTED` / `MQTT_EVENT_DATA` | 关键事件 ID |

> 进阶：想让板子"掉线自动重连""断网缓存数据"，去看 `esp_mqtt_client` 的 `auto_reconnect` 与
> `outgoing_store` 选项；更复杂的本地 Broker 可用仓库 `47-lwIP协议栈` 笔记打底。
