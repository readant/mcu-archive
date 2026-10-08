---
title: 第51章 WiFi一键配网（SmartConfig）
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - WiFi
  - SmartConfig
  - 配网
aliases:
  - SmartConfig
  - WiFi配网
  - 一键配网
---

# 第51章 WiFi一键配网（SmartConfig）

## 概述

SmartConfig（一键配网）是一种让IoT设备无需屏幕和键盘即可连接WiFi网络的技术。用户只需通过手机APP将WiFi的SSID和密码编码后广播出去，ESP32-S3接收到配网信息后即可自动连接WiFi。

本实验基于正点原子ESP32-S3开发板，使用ESP-IDF框架实现SmartConfig一键配网功能。

## 核心知识点

### SmartConfig协议原理

SmartConfig的工作流程如下：

1. **手机端**：用户在手机APP中输入WiFi的SSID和密码，APP将密码信息编码为一系列UDP广播/组播数据包发送到局域网中
2. **设备端**：ESP32-S3开启WiFi监听模式，接收并解析这些数据包，提取出SSID和密码
3. **连接WiFi**：设备使用获取到的SSID和密码连接路由器
4. **保存信息**：连接成功后，将WiFi信息保存到NVS（Non-Volatile Storage）中，下次开机自动连接

> [!tip] ESP-Touch配网
> ESP-Touch是乐鑫官方提供的SmartConfig实现方案，配套手机APP可在应用商店下载。ESP32-S3内置了对ESP-Touch协议的支持，使用起来非常方便。

### 配网流程

```mermaid
graph TD
    A[设备上电] --> B{NVS中是否有WiFi信息?}
    B -->|有| C[尝试连接WiFi]
    B -->|没有| D[开启SmartConfig]
    C -->|成功| E[进入正常工作模式]
    C -->|失败| D
    D --> F[等待手机APP配网]
    F --> G[收到配网信息]
    G --> H[连接WiFi]
    H -->|成功| I[保存WiFi信息到NVS]
    I --> E
    H -->|失败| D
```

### 配网状态事件

SmartConfig过程中会产生一系列事件，通过事件循环系统通知应用程序：

| 事件 | 说明 |
|------|------|
| `SC_EVENT_GOT_SSID_PSWD` | 成功获取到SSID和密码 |
| `SC_EVENT_SEND_ACK_DONE` | 向手机发送确认完成 |
| `SC_EVENT_LINK_OVER` | 配网流程结束 |

## 关键API函数

### esp_smartconfig_start()

```c
/**
 * @brief 开始SmartConfig配网
 *
 * @param config SmartConfig配置参数
 * @return esp_err_t ESP_OK成功，其他失败
 */
esp_err_t esp_smartconfig_start(const smartconfig_start_config_t *config);
```

**smartconfig_start_config_t 结构体**：

```c
typedef struct {
    bool enable_log;          // 是否启用日志
    int log_level;            // 日志级别
    smartconfig_type_t type;  // SmartConfig类型（SC_TYPE_ESPTOUCH / SC_TYPE_AIRKISS / SC_TYPE_ESPTOUCH_AIRKISS）
} smartconfig_start_config_t;
```

### esp_smartconfig_stop()

```c
/**
 * @brief 停止SmartConfig配网
 *
 * @return esp_err_t ESP_OK成功，其他失败
 */
esp_err_t esp_smartconfig_stop(void);
```

### SC_EVENT事件处理

SmartConfig事件通过ESP-IDF的默认事件循环传递，需要注册事件处理函数：

```c
// 注册SmartConfig事件处理
esp_event_handler_instance_register(
    SC_EVENT,                          // SmartConfig事件基
    ESP_EVENT_ANY_ID,                  // 所有SmartConfig事件
    event_handler,                     // 事件处理函数
    NULL,                              // 用户数据
    &instance_any                      // 事件实例句柄
);
```

## 代码示例

### SmartConfig一键配网完整示例

```c
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/event_groups.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "esp_smartconfig.h"

static const char *TAG = "SMARTCONFIG";

#define ESP_WIFI_SSID      ""  // 不预设SSID，使用SmartConfig获取
#define ESP_WIFI_PASS      ""
#define SMARTCONFIG_MAXIMUM_RETRY  5

/* FreeRTOS事件组，用于WiFi连接状态同步 */
static EventGroupHandle_t s_wifi_event_group;

/* WiFi事件位 */
#define WIFI_CONNECTED_BIT  BIT0
#define WIFI_FAIL_BIT       BIT1
#define ESPTOUCH_DONE_BIT   BIT2

static int s_retry_num = 0;

/**
 * @brief WiFi事件处理函数
 */
static void event_handler(void *arg, esp_event_base_t event_base,
                          int32_t event_id, void *event_data)
{
    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_DISCONNECTED) {
        if (s_retry_num < SMARTCONFIG_MAXIMUM_RETRY) {
            esp_wifi_connect();
            s_retry_num++;
            ESP_LOGI(TAG, "重试连接WiFi... (%d/%d)", s_retry_num, SMARTCONFIG_MAXIMUM_RETRY);
        } else {
            xEventGroupSetBits(s_wifi_event_group, WIFI_FAIL_BIT);
        }
        ESP_LOGI(TAG, "连接WiFi失败");
    } else if (event_base == IP_EVENT && event_id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *event = (ip_event_got_ip_t *)event_data;
        ESP_LOGI(TAG, "获取到IP地址: " IPSTR, IP2STR(&event->ip_info.ip));
        s_retry_num = 0;
        xEventGroupSetBits(s_wifi_event_group, WIFI_CONNECTED_BIT);
    } else if (event_base == SC_EVENT && event_id == SC_EVENT_GOT_SSID_PSWD) {
        ESP_LOGI(TAG, "收到SmartConfig配网信息");
        smartconfig_event_got_ssid_pswd_t *evt = (smartconfig_event_got_ssid_pswd_t *)event_data;

        wifi_config_t wifi_config;
        memset(&wifi_config, 0, sizeof(wifi_config));
        memcpy(wifi_config.sta.ssid, evt->ssid, sizeof(wifi_config.sta.ssid));
        memcpy(wifi_config.sta.password, evt->password, sizeof(wifi_config.sta.password));

        ESP_LOGI(TAG, "SSID: %s", wifi_config.sta.ssid);
        ESP_LOGI(TAG, "密码: %s", wifi_config.sta.password);

        /* 断开之前的连接，使用新的WiFi信息重新连接 */
        esp_wifi_disconnect();
        esp_wifi_set_config(WIFI_IF_STA, &wifi_config);
        esp_wifi_connect();

    } else if (event_base == SC_EVENT && event_id == SC_EVENT_SEND_ACK_DONE) {
        xEventGroupSetBits(s_wifi_event_group, ESPTOUCH_DONE_BIT);
    }
}

/**
 * @brief 初始化WiFi并开始SmartConfig
 */
static void wifi_init_smartconfig(void)
{
    s_wifi_event_group = xEventGroupCreate();

    /* 1. 初始化TCP/IP协议栈 */
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();

    /* 2. 初始化WiFi */
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));

    /* 3. 注册事件处理函数 */
    esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID, &event_handler, NULL, NULL);
    esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP, &event_handler, NULL, NULL);
    esp_event_handler_instance_register(SC_EVENT, ESP_EVENT_ANY_ID, &event_handler, NULL, NULL);

    /* 4. 启动WiFi STA模式 */
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_start());

    ESP_LOGI(TAG, "WiFi初始化完成，等待SmartConfig...");

    /* 5. 开始SmartConfig配网 */
    smartconfig_start_config_t sc_config = {
        .enable_log = true,
        .log_level = ESP_LOG_INFO,
        .type = SC_TYPE_ESPTOUCH,  // 使用ESP-Touch协议
    };
    ESP_ERROR_CHECK(esp_smartconfig_start(&sc_config));

    /* 6. 等待配网完成 */
    EventBits_t bits = xEventGroupWaitBits(s_wifi_event_group,
                                           WIFI_CONNECTED_BIT | ESPTOUCH_DONE_BIT,
                                           pdFALSE, pdFALSE, portMAX_DELAY);

    if (bits & WIFI_CONNECTED_BIT) {
        ESP_LOGI(TAG, "WiFi连接成功!");
    }
    if (bits & ESPTOUCH_DONE_BIT) {
        ESP_LOGI(TAG, "SmartConfig配网完成!");
        esp_smartconfig_stop();  // 停止SmartConfig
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

    /* 初始化WiFi并开始SmartConfig配网 */
    wifi_init_smartconfig();

    ESP_LOGI(TAG, "设备已连接WiFi，进入正常工作模式");
}
```

## 注意事项

> [!warning] 配网超时处理
> SmartConfig没有内置超时机制，建议在应用层添加超时逻辑。如果超过一定时间（如60秒）仍未收到配网信息，可以重新启动SmartConfig或进入其他模式。

> [!important] WiFi信息持久化
> 配网成功后，建议将SSID和密码保存到==NVS（Non-Volatile Storage）==中。这样设备重启后可以直接从NVS读取WiFi信息进行连接，无需每次都重新配网。

> [!note] SmartConfig类型选择
> - `SC_TYPE_ESPTOUCH`：乐鑫ESP-Touch协议，仅支持2.4GHz
> - `SC_TYPE_AIRKISS`：微信AirKiss协议
> - `SC_TYPE_ESPTOUCH_AIRKISS`：同时支持两种协议

> [!tip] 配网与热点模式结合
> 如果SmartConfig配网失败，可以切换到AP模式（参见[[50-WiFi热点]]），让用户通过Web页面配置WiFi信息，提高配网成功率。

> [!warning] 安全性考虑
> SmartConfig过程中WiFi密码以明文在空中传播，存在被窃听的风险。建议：
> 1. 配网完成后尽快关闭SmartConfig
> 2. 生产环境中考虑使用蓝牙辅助配网（BLE + WiFi）
> 3. 使用WPA3加密提高WiFi安全性

## 相关笔记

- [[50-WiFi热点]] - WiFi热点模式配置
- [[52-UDP通信]] - UDP通信协议详解

---

> 上一篇：[[50-WiFi热点]] | 下一篇：[[52-UDP通信]]
