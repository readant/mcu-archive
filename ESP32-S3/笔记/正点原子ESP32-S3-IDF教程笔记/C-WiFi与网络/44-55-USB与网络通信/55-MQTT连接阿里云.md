---
title: 第55章 基于MQTT协议连接阿里云服务器
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - MQTT
  - 阿里云
  - IoT
  - 物联网
aliases:
  - MQTT
  - 阿里云IoT
  - 物联网通信
---

# 第55章 基于MQTT协议连接阿里云服务器

## 概述

MQTT（Message Queuing Telemetry Transport）是一种==轻量级的发布/订阅==消息传输协议，专为低带宽和不稳定网络环境设计，是IoT（物联网）领域最广泛使用的通信协议之一。

本章基于正点原子ESP32-S3开发板，使用ESP-MQTT组件连接阿里云IoT平台，实现设备数据的上报和远程控制。

## 核心知识点

### MQTT协议介绍

MQTT协议运行在TCP/IP之上，具有以下特点：

| 特性 | 说明 |
|------|------|
| ==轻量级== | 协议头部最小仅2字节，适合资源受限设备 |
| ==发布/订阅模式== | 解耦消息发送者和接收者 |
| ==多种QoS== | 支持3种服务质量等级 |
| ==遗嘱消息== | 设备异常断开时自动发布预设消息 |
| ==保留消息== | Broker保留最新消息供新订阅者获取 |

### MQTT核心概念

```mermaid
graph LR
    A[Publisher<br/>发布者] -->|Publish| B[Broker<br/>消息代理]
    C[Subscriber<br/>订阅者] -->|Subscribe| B
    B -->|Forward| C
    D[Subscriber<br/>订阅者] -->|Subscribe| B
    B -->|Forward| D
```

| 概念 | 说明 |
|------|------|
| ==Broker== | 消息代理服务器，负责接收和分发消息（如阿里云IoT） |
| ==Topic== | 消息主题，用于消息路由（类似URL路径，如 `/device/data`） |
| ==Publish== | 发布消息到指定Topic |
| ==Subscribe== | 订阅感兴趣的主题 |
| ==QoS== | 服务质量等级（0/1/2） |

### QoS服务质量等级

| QoS等级 | 名称 | 说明 | 适用场景 |
|---------|------|------|----------|
| ==QoS 0== | 最多一次 | 发送即忘，不保证到达 | 传感器数据上报（丢一两条无所谓） |
| ==QoS 1== | 至少一次 | 保证消息至少到达一次（可能重复） | 重要指令下发 |
| ==QoS 2== | 恰好一次 | 保证消息恰好到达一次（不丢不重） | 计费系统等严格要求场景 |

### 阿里云IoT平台配置

> [!important] 阿里云IoT平台配置步骤
> 1. 登录[阿里云IoT控制台](https://iot.console.aliyun.com/)
> 2. 创建产品（选择自定义品类或标准品类）
> 3. 添加设备，获取==设备三元组==
> 4. 定义Topic（物模型Topic或自定义Topic）
> 5. 配置数据解析脚本（如使用自定义格式）

### 设备三元组

阿里云IoT平台的每个设备都有唯一的三元组标识：

| 参数 | 说明 | 示例 |
|------|------|------|
| ==ProductKey== | 产品唯一标识 | `a1B2cD3eF4g` |
| ==DeviceName== | 设备名称 | `ESP32_S3_Device` |
| ==DeviceSecret== | 设备密钥 | `xxxxxxxxxxxxxxxxxxxxxxxx` |

> [!warning] 设备安全
> DeviceSecret是设备的私钥，==严禁泄露==。不要将DeviceSecret硬编码在公开的代码仓库中，建议使用NVS加密存储。

### MQTT over TLS

阿里云IoT平台要求使用==TLS（SSL/TLS）==加密连接（端口8883），确保数据传输安全。ESP32-S3内置硬件加密加速，可以高效处理TLS加密。

## 关键API函数

### esp_mqtt_client_init()

```c
/**
 * @brief 初始化MQTT客户端
 *
 * @param config MQTT客户端配置
 * @return esp_mqtt_client_handle_t 客户端句柄
 */
esp_mqtt_client_handle_t esp_mqtt_client_init(const esp_mqtt_client_config_t *config);
```

**esp_mqtt_client_config_t 配置结构体（关键字段）**：

```c
esp_mqtt_client_config_t mqtt_cfg = {
    .broker = {
        .address = {
            .uri = "mqtts://a1B2cD3eF4g.iot-as-mqtt.cn-shanghai.aliyuncs.com",
            .port = 8883,
        },
        .verification = {
            .certificate = (const char *)alibaba_cloud_ca_cert_pem,  // CA证书
        },
    },
    .credentials = {
        .client_id = "ESP32_S3_Device|securemode=3,signmethod=hmacsha1|",
        .username = "ESP32_S3_Device&a1B2cD3eF4g",
        .authentication = {
            .password = "xxxxxxxxxxxxxxxxxxxxxxxx",  // 加密后的密码
        },
    },
};
```

### esp_mqtt_client_register_event()

```c
/**
 * @brief 注册MQTT事件处理函数
 *
 * @param client    MQTT客户端句柄
 * @param event_id  事件ID
 * @param handler   事件处理函数
 * @param handler_args  传递给处理函数的用户数据
 * @return esp_err_t
 */
esp_err_t esp_mqtt_client_register_event(esp_mqtt_client_handle_t client,
                                         esp_mqtt_event_id_t event_id,
                                         esp_event_handler_t handler,
                                         void *handler_args);
```

### esp_mqtt_client_start()

```c
/**
 * @brief 启动MQTT客户端，连接Broker
 *
 * @param client  MQTT客户端句柄
 * @return esp_err_t
 */
esp_err_t esp_mqtt_client_start(esp_mqtt_client_handle_t client);
```

### esp_mqtt_client_publish()

```c
/**
 * @brief 发布消息到指定Topic
 *
 * @param client  MQTT客户端句柄
 * @param topic   主题
 * @param data    消息数据
 * @param len     数据长度
 * @param qos     QoS等级（0/1/2）
 * @param retain  是否保留消息
 * @return int    消息ID（QoS>0时有效），-1失败
 */
int esp_mqtt_client_publish(esp_mqtt_client_handle_t client,
                            const char *topic, const char *data,
                            int len, int qos, int retain);
```

### esp_mqtt_client_subscribe()

```c
/**
 * @brief 订阅主题
 *
 * @param client  MQTT客户端句柄
 * @param topic   主题（支持通配符: + 单层, # 多层）
 * @param qos     QoS等级
 * @return int    消息ID，-1失败
 */
int esp_mqtt_client_subscribe(esp_mqtt_client_handle_t client,
                              const char *topic, int qos);
```

### esp_mqtt_client_unsubscribe()

```c
/**
 * @brief 取消订阅主题
 *
 * @param client  MQTT客户端句柄
 * @param topic   主题
 * @return int    消息ID，-1失败
 */
int esp_mqtt_client_unsubscribe(esp_mqtt_client_handle_t client,
                                const char *topic);
```

## 代码示例

### 连接阿里云IoT平台并发布/订阅数据

```c
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "esp_mqtt.h"
#include "esp_mqtt_client_config.h"

static const char *TAG = "ALIYUN_MQTT";

/* ============ 阿里云IoT配置 ============ */
#define PRODUCT_KEY     "a1B2cD3eF4g"       // 替换为你的ProductKey
#define DEVICE_NAME     "ESP32_S3_Device"    // 替换为你的DeviceName
#define DEVICE_SECRET   "xxxxxxxxxxxxxxxx"   // 替换为你的DeviceSecret
#define REGION_ID       "cn-shanghai"        // 区域ID

/* 阿里云MQTT Broker地址 */
#define MQTT_BROKER_URI "mqtts://" PRODUCT_KEY ".iot-as-mqtt." REGION_ID ".aliyuncs.com"
#define MQTT_PORT       8883

/* Topic定义 */
#define TOPIC_PROP_POST    "/sys/" PRODUCT_KEY "/" DEVICE_NAME "/thing/event/property/post"
#define TOPIC_PROP_SET     "/sys/" PRODUCT_KEY "/" DEVICE_NAME "/thing/service/property/set"
#define TOPIC_PROP_REPLY   "/sys/" PRODUCT_KEY "/" DEVICE_NAME "/thing/event/property/post/reply"

/* 阿里云CA证书（TLS加密用） */
extern const char aliyun_root_ca_pem[] asm("_binary_alicloud_pem_start");

static esp_mqtt_client_handle_t mqtt_client = NULL;

/**
 * @brief MQTT事件处理函数
 */
static void mqtt_event_handler(void *handler_args, esp_event_base_t base,
                               int32_t event_id, void *event_data)
{
    esp_mqtt_event_handle_t event = event_data;
    switch ((esp_mqtt_event_id_t)event_id) {
        case MQTT_EVENT_CONNECTED:
            ESP_LOGI(TAG, "已连接到阿里云MQTT Broker");

            /* 订阅属性设置Topic（接收云端下发指令） */
            esp_mqtt_client_subscribe(mqtt_client, TOPIC_PROP_SET, 1);
            ESP_LOGI(TAG, "已订阅Topic: %s", TOPIC_PROP_SET);

            /* 发布设备属性数据 */
            char post_data[256];
            snprintf(post_data, sizeof(post_data),
                     "{\"id\":\"1\",\"version\":\"1.0\",\"params\":"
                     "{\"Temperature\":%.1f,\"Humidity\":%.1f,\"Light\":%d}}",
                     25.5, 60.2, 800);
            esp_mqtt_client_publish(mqtt_client, TOPIC_PROP_POST,
                                   post_data, 0, 1, 0);
            ESP_LOGI(TAG, "已发布属性数据: %s", post_data);
            break;

        case MQTT_EVENT_DISCONNECTED:
            ESP_LOGW(TAG, "与MQTT Broker断开连接");
            break;

        case MQTT_EVENT_SUBSCRIBED:
            ESP_LOGI(TAG, "订阅成功, msg_id=%d", event->msg_id);
            break;

        case MQTT_EVENT_UNSUBSCRIBED:
            ESP_LOGI(TAG, "取消订阅成功, msg_id=%d", event->msg_id);
            break;

        case MQTT_EVENT_PUBLISHED:
            ESP_LOGI(TAG, "消息发布成功, msg_id=%d", event->msg_id);
            break;

        case MQTT_EVENT_DATA:
            ESP_LOGI(TAG, "收到消息:");
            ESP_LOGI(TAG, "  Topic: %.*s", event->topic_len, event->topic);
            ESP_LOGI(TAG, "  Data: %.*s", event->data_len, event->data);

            /* 解析云端下发的属性设置 */
            // TODO: 解析JSON数据并执行相应操作
            break;

        case MQTT_EVENT_ERROR:
            ESP_LOGE(TAG, "MQTT错误事件");
            if (event->error_handle->error_type == MQTT_ERROR_TYPE_TCP_TRANSPORT) {
                ESP_LOGE(TAG, "  TCP传输错误: %s",
                         esp_err_to_name(event->error_handle->esp_tls_last_esp_err));
            }
            break;

        default:
            ESP_LOGI(TAG, "其他MQTT事件: %d", event_id);
            break;
    }
}

/**
 * @brief 初始化MQTT客户端并连接阿里云
 */
static void aliyun_mqtt_init(void)
{
    /* 构建MQTT客户端ID */
    char client_id[128];
    snprintf(client_id, sizeof(client_id),
             "%s|securemode=3,signmethod=hmacsha1|",
             DEVICE_NAME);

    /* 构建用户名 */
    char username[128];
    snprintf(username, sizeof(username),
             "%s&%s", DEVICE_NAME, PRODUCT_KEY);

    /* 构建密码（需要使用DeviceSecret进行HMAC-SHA1加密）
     * 实际项目中应使用mqtt_gen_passwd()函数生成 */
    char password[128];
    // mqtt_gen_passwd(CLIENT_ID, USERNAME, DEVICE_SECRET, password);
    snprintf(password, sizeof(password), "%s", "YOUR_CALCULATED_PASSWORD");

    /* MQTT客户端配置 */
    esp_mqtt_client_config_t mqtt_cfg = {
        .broker = {
            .address = {
                .uri = MQTT_BROKER_URI,
                .port = MQTT_PORT,
            },
            .verification = {
                .certificate = aliyun_root_ca_pem,
            },
        },
        .credentials = {
            .client_id = client_id,
            .username = username,
            .authentication = {
                .password = password,
            },
        },
    };

    /* 初始化MQTT客户端 */
    mqtt_client = esp_mqtt_client_init(&mqtt_cfg);

    /* 注册事件处理 */
    esp_mqtt_client_register_event(mqtt_client, ESP_EVENT_ANY_ID,
                                   mqtt_event_handler, NULL);

    /* 启动MQTT客户端 */
    esp_mqtt_client_start(mqtt_client);
    ESP_LOGI(TAG, "MQTT客户端已启动，正在连接阿里云...");
}

/**
 * @brief 定时发布传感器数据任务
 */
static void mqtt_publish_task(void *pvParameters)
{
    while (1) {
        if (mqtt_client != NULL) {
            /* 模拟传感器数据 */
            float temperature = 25.0 + (float)(rand() % 100) / 10.0;
            float humidity = 50.0 + (float)(rand() % 200) / 10.0;
            int light = 500 + rand() % 500;

            /* 构建阿里云物模型JSON格式 */
            char post_data[512];
            snprintf(post_data, sizeof(post_data),
                     "{\"id\":\"%ld\",\"version\":\"1.0\",\"params\":"
                     "{\"Temperature\":%.1f,\"Humidity\":%.1f,\"Light\":%d}}",
                     esp_timer_get_time() / 1000, temperature, humidity, light);

            /* 发布数据 */
            int result = esp_mqtt_client_publish(mqtt_client,
                                                 TOPIC_PROP_POST,
                                                 post_data, 0, 1, 0);
            if (result >= 0) {
                ESP_LOGI(TAG, "数据发布成功: T=%.1f, H=%.1f%%, L=%d",
                         temperature, humidity, light);
            } else {
                ESP_LOGE(TAG, "数据发布失败");
            }
        }

        vTaskDelay(pdMS_TO_TICKS(10000));  // 每10秒发布一次
    }
}

void app_main(void)
{
    /* 初始化NVS */
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    /* 初始化WiFi（STA模式） */
    wifi_init_sta();  // 参见WiFi初始化代码

    /* 初始化MQTT并连接阿里云 */
    aliyun_mqtt_init();

    /* 创建数据发布任务 */
    xTaskCreate(mqtt_publish_task, "mqtt_publish", 4096, NULL, 5, NULL);
}
```

## 注意事项

> [!warning] TLS证书配置
> 阿里云IoT平台使用TLS加密连接，需要配置==CA根证书==。证书文件通常以 `.pem` 格式存储，可以通过 `mbgc` 工具将证书文件嵌入到程序中：
> ```bash
> mbedgssl-cert-to-c-code aliyun_root_ca.pem aliyun_root_ca
> ```
> 生成的 `.c` 文件中包含 `_binary_aliyun_root_ca_pem_start` 和 `_binary_aliyun_root_ca_pem_end` 符号。

> [!important] 设备认证方式
> 阿里云IoT支持多种认证方式：
> 1. ==一机一密==：每个设备使用独立的DeviceSecret（推荐，安全性高）
> 2. ==一型一密==：同一产品下所有设备使用ProductSecret动态注册
> 3. ==证书认证==：使用X.509证书（安全性最高）

> [!tip] MQTT连接参数生成
> 阿里云MQTT的ClientID、Username和Password需要按照特定规则生成：
> - ClientID: `{DeviceName}|securemode=3,signmethod=hmacsha1|`
> - Username: `{DeviceName}&{ProductKey}`
> - Password: 使用HMAC-SHA1对 `{clientId}${DeviceName}productKey` 进行签名

> [!note] 断线重连
> ESP-MQTT组件内置了自动重连机制。当连接断开后，组件会自动尝试重新连接。可以通过配置 `network.reconnect_timeout_ms` 和 `network.disable_auto_reconnect` 来控制重连行为。

> [!warning] 消息频率限制
> 阿里云IoT平台对消息频率有限制（通常每秒最多50条消息），超出限制会被限流。建议合理控制发布频率，并对数据进行本地缓存和批量上报。

## 相关笔记

- [[54-TCP-Server]] - TCP服务器实现（MQTT基于TCP）
- [[56-网络摄像头]] - 网络摄像头实验

---

> 上一篇：[[54-TCP-Server]] | 下一篇：[[56-网络摄像头]]
