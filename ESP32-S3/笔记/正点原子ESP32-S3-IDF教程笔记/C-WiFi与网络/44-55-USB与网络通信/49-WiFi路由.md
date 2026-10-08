---
title: 第49章 WiFi路由/中继
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - WiFi
  - 路由
  - 中继
  - AP+STA
  - ESP-NOW
aliases:
  - WiFi路由
  - WiFi中继
  - WiFi Repeater
  - AP+STA模式
  - ESP-NOW
---

# 第49章 WiFi路由/中继

## 概述

本章介绍ESP32-S3的 ==WiFi路由/中继== 功能，即同时使用STA和AP模式，将一个WiFi网络的信号转发给其他设备。此外，本章还简要介绍 ==ESP-NOW== 协议，一种由乐鑫开发的轻量级无线通信协议。

## 核心知识点

### 1. WiFi路由模式（AP+STA同时工作）

AP+STA模式允许ESP32-S3 ==同时作为WiFi客户端和热点==：

```
互联网
    |
    v
+--------+    WiFi    +--------+    WiFi    +--------+
| 路由器  | <=======> |ESP32-S3| <=======> | 设备B  |
| (AP)   |           |AP+STA  |           | (手机)  |
+--------+           +--------+           +--------+
                          ^
                          | WiFi
                          |
                     +--------+
                     | 设备A  |
                     | (PC)   |
                     +--------+
```

工作原理：

1. ESP32-S3以 ==STA模式== 连接到上游路由器（获取互联网访问）
2. 同时以 ==AP模式== 创建一个WiFi热点
3. 其他设备连接到ESP32-S3的热点
4. ESP32-S3在两个网络之间 ==转发数据==

> [!important] 路由功能
> ESP32-S3在AP+STA模式下可以充当 ==简单的路由器==，实现网络地址转发。但需要注意，ESP32-S3的处理能力有限，不适合高吞吐量场景。

### 2. 中继原理

WiFi中继的核心是 ==数据包转发==：

```
设备A -> ESP32-S3(AP) -> ESP32-S3(STA) -> 路由器 -> 互联网

互联网 -> 路由器 -> ESP32-S3(STA) -> ESP32-S3(AP) -> 设备A
```

转发过程：

1. ESP32-S3的AP接口收到设备A的数据包
2. 将数据包通过STA接口转发给路由器
3. 路由器将数据包发送到互联网
4. 反向路径类似

> [!warning] 性能限制
> - ESP32-S3的WiFi ==只有一个射频通道==，AP和STA ==时分复用== 同一个射频
> - 实际吞吐量约为单独模式的一半
> - 不适合需要高带宽的应用场景

### 3. ESP-NOW简介

ESP-NOW是乐鑫开发的 ==轻量级无线通信协议==：

| 特性 | 说明 |
|------|------|
| 通信方式 | 点对点/一对多 |
| 无需路由器 | 设备之间直接通信 |
| 传输速度 | 最高1Mbps |
| 通信距离 | 约200米（开阔环境） |
| 加密支持 | CCMP加密 |
| 延迟 | 极低（<1ms） |

```
ESP-NOW通信模型：

+--------+    ESP-NOW    +--------+
|ESP32-A | <===========> |ESP32-B |
+--------+               +--------+
     |                         |
     +-------> ESP32-C <------+
              ESP-NOW

支持一对多通信（最多20个设备）
```

> [!tip] ESP-NOW vs WiFi
> - ESP-NOW ==不需要WiFi路由器==，设备之间直接通信
> - 通信延迟 ==远低于WiFi==（无需连接、认证过程）
> - 适合 ==传感器网络==、==遥控器== 等场景
> - ESP-NOW和WiFi可以 ==同时工作==（共用同一射频）

## 关键API函数

### AP+STA模式配置

```c
#include "esp_wifi.h"
#include "esp_netif.h"

/**
 * @brief  设置WiFi模式为AP+STA
 */
esp_err_t esp_wifi_set_mode(wifi_mode_t mode);
/* 使用: esp_wifi_set_mode(WIFI_MODE_APSTA); */

/**
 * @brief  创建默认STA接口
 */
esp_netif_t *esp_netif_create_default_wifi_sta(void);

/**
 * @brief  创建默认AP接口
 */
esp_netif_t *esp_netif_create_default_wifi_ap(void);

/**
 * @brief  设置WiFi配置（STA或AP）
 * @param  interface: WiFi接口 (WIFI_IF_STA / WIFI_IF_AP)
 * @param  config: 配置结构体
 */
esp_err_t esp_wifi_set_config(wifi_interface_t interface,
                               const wifi_config_t *config);

/**
 * @brief  获取WiFi配置
 */
esp_err_t esp_wifi_get_config(wifi_interface_t interface,
                               wifi_config_t *config);
```

### STA配置结构体

```c
typedef struct {
    uint8_t ssid[32];         /* 要连接的SSID */
    uint8_t password[64];     /* 密码 */
    wifi_scan_method_t scan_method;       /* 扫描方法 */
    bool bssid_set;           /* 是否指定BSSID */
    uint8_t bssid[6];         /* 指定的BSSID */
    uint8_t channel;          /* 信道 (0=自动) */
    uint16_t listen_interval; /* 监听间隔 */
    wifi_sort_method_t sort_method;       /* 排序方法 */
    wifi_auth_mode_t threshold;           /* 阈值 */
    wifi_pmf_config_t pmf_cfg;            /* PMF配置 */
    uint32_t sae_pwe_h2e;     /* SAE H2E模式 */
    uint8_t *sae_password;    /* SAE密码 */
} wifi_sta_config_t;
```

### AP配置结构体

```c
typedef struct {
    uint8_t ssid[32];         /* 热点SSID */
    uint8_t password[64];     /* 热点密码 */
    uint8_t ssid_len;         /* SSID长度 */
    uint8_t channel;          /* 信道 */
    wifi_auth_mode_t authmode;  /* 认证模式 */
    uint8_t ssid_hidden;      /* 是否隐藏SSID */
    uint8_t max_connection;   /* 最大连接数 */
    uint16_t beacon_interval; /* 信标间隔 */
} wifi_ap_config_t;
```

### IP转发API

```c
#include "esp_netif.h"

/**
 * @brief  启用IP转发（NAT）
 * @param  esp_netif_in: 入口网络接口
 * @param  esp_netif_out: 出口网络接口
 */
esp_err_t esp_netif_napt_enable(esp_netif_t *esp_netif);
```

## 代码示例

### WiFi中继配置

```c
#include "esp_log.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "nvs_flash.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "WiFi_RELAY";

/* 上游路由器配置 */
#define UPSTREAM_SSID     "HomeWiFi"
#define UPSTREAM_PASSWORD "password123"

/* 本地热点配置 */
#define LOCAL_SSID        "ESP32_Relay"
#define LOCAL_PASSWORD    "relay1234"
#define LOCAL_CHANNEL     6
#define LOCAL_MAX_CONN    4

static esp_netif_t *sta_netif = NULL;
static esp_netif_t *ap_netif = NULL;

/**
 * @brief  WiFi事件处理
 */
static void wifi_event_handler(void *arg,
                                esp_event_base_t event_base,
                                int32_t event_id,
                                void *event_data)
{
    if (event_base == WIFI_EVENT)
    {
        switch (event_id)
        {
        case WIFI_EVENT_STA_START:
            ESP_LOGI(TAG, "STA已启动，开始连接上游路由器...");
            esp_wifi_connect();
            break;

        case WIFI_EVENT_STA_CONNECTED:
            ESP_LOGI(TAG, "已连接到上游路由器");
            break;

        case WIFI_EVENT_STA_DISCONNECTED:
            ESP_LOGW(TAG, "与上游路由器断开，尝试重连...");
            esp_wifi_connect();
            break;

        case WIFI_EVENT_AP_START:
            ESP_LOGI(TAG, "AP热点已启动: %s", LOCAL_SSID);
            break;

        default:
            break;
        }
    }
    else if (event_base == IP_EVENT)
    {
        if (event_id == IP_EVENT_STA_GOT_IP)
        {
            ip_event_got_ip_t *event =
                (ip_event_got_ip_t *)event_data;
            ESP_LOGI(TAG, "获取到IP: %s",
                     ip4addr_ntoa(&event->ip_info.ip));

            /* 获取IP后启用NAT转发 */
            esp_netif_napt_enable(ap_netif);
            ESP_LOGI(TAG, "NAT转发已启用");
        }
    }
}

/**
 * @brief  WiFi中继初始化
 */
void wifi_relay_init(void)
{
    /* 1. 初始化NVS */
    nvs_flash_init();

    /* 2. 初始化网络接口 */
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    /* 3. 创建STA和AP网络接口 */
    sta_netif = esp_netif_create_default_wifi_sta();
    ap_netif = esp_netif_create_default_wifi_ap();

    /* 4. 初始化WiFi驱动 */
    wifi_init_config_t cfg = wifi_init_config_default();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));

    /* 5. 注册事件处理 */
    esp_event_handler_register(WIFI_EVENT,
                                ESP_EVENT_ANY_ID,
                                wifi_event_handler, NULL);
    esp_event_handler_register(IP_EVENT,
                                IP_EVENT_STA_GOT_IP,
                                wifi_event_handler, NULL);

    /* 6. 设置AP+STA模式 */
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_APSTA));

    /* 7. 配置STA（连接上游路由器） */
    wifi_config_t sta_config = {
        .sta = {
            .ssid = UPSTREAM_SSID,
            .password = UPSTREAM_PASSWORD,
            .threshold.authmode = WIFI_AUTH_WPA2_PSK,
        },
    };
    ESP_ERROR_CHECK(esp_wifi_set_config(
        WIFI_IF_STA, &sta_config));

    /* 8. 配置AP（创建本地热点） */
    wifi_config_t ap_config = {
        .ap = {
            .ssid = LOCAL_SSID,
            .password = LOCAL_PASSWORD,
            .ssid_len = strlen(LOCAL_SSID),
            .channel = LOCAL_CHANNEL,
            .authmode = WIFI_AUTH_WPA2_PSK,
            .max_connection = LOCAL_MAX_CONN,
            .ssid_hidden = 0,
        },
    };
    ESP_ERROR_CHECK(esp_wifi_set_config(
        WIFI_IF_AP, &ap_config));

    /* 9. 启动WiFi */
    ESP_ERROR_CHECK(esp_wifi_start());

    ESP_LOGI(TAG, "WiFi中继初始化完成");
    ESP_LOGI(TAG, "上游: %s", UPSTREAM_SSID);
    ESP_LOGI(TAG, "热点: %s (密码: %s)", LOCAL_SSID, LOCAL_PASSWORD);
}

void app_main(void)
{
    wifi_relay_init();
}
```

## 注意事项

> [!warning] 信道冲突
> - AP和STA ==必须工作在同一信道==（或相邻信道）
> - 如果上游路由器使用信道1，ESP32-S3的AP也应该使用信道1或6
> - 不同信道会导致频繁切换，严重影响性能

> [!warning] IP地址冲突
> - AP模式的DHCP网段不能与上游路由器的网段 ==重叠==
> - 例如：上游路由器网段为192.168.1.x，AP网段应设为192.168.4.x
> - ESP-IDF默认AP网段为 ==192.168.4.0/24==

> [!tip] NAT转发
> - 使用 `esp_netif_napt_enable()` 启用 ==NAT（网络地址转换）==
> - NAT允许连接到ESP32-S3热点的设备访问互联网
> - 需要在menuconfig中启用NAT支持

> [!note] ESP-NOW使用
> - ESP-NOW可以作为WiFi的补充，用于设备间的 ==低延迟通信==
> - ESP-NOW和WiFi可以同时工作
> - 使用ESP-NOW需要包含 `esp_now.h` 头文件

> [!important] 应用场景
> - WiFi中继适合 ==扩展WiFi覆盖范围== 的场景
> - 也适合需要 ==隔离网络== 的场景（如访客网络）
> - 不适合需要高吞吐量的场景

## 相关链接

- [[48-WiFi扫描]] - WiFi扫描实验（上一章）
- [[50-WiFi热点]] - WiFi热点（下一章）

---

> 上一篇：[[48-WiFi扫描]] | 下一篇：[[50-WiFi热点]]
