---
title: 第50章 WiFi热点
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - WiFi
  - AP模式
  - 热点
  - DHCP
aliases:
  - WiFi热点
  - WiFi AP
  - Access Point
  - WiFi热点模式
---

# 第50章 WiFi热点（AP模式）

## 概述

本章详细介绍ESP32-S3的 ==WiFi AP（Access Point）模式==，即创建WiFi热点供其他设备连接。AP模式是IoT设备中非常实用的功能，可以用于设备配网、局域网控制、数据传输等场景。

## 核心知识点

### 1. AP模式概述

AP模式下，ESP32-S3充当 ==无线接入点==，其他设备（手机、PC、其他ESP32等）可以连接到它：

```
+--------+    WiFi    +--------+
|ESP32-S3| <=======> | 手机A  |
| (AP)   | <=======> | 手机B  |
|192.168 | <=======> | PC     |
|.4.1    |           +--------+
+--------+
  |
  | 可选：通过STA模式连接互联网
  v
+--------+
| 路由器  |
+--------+
```

### 2. AP配置参数

| 参数 | 说明 | 典型值 |
|------|------|--------|
| ==SSID== | 热点名称，最多32字节 | "ESP32-AP" |
| ==password== | 密码，8~63字节 | "12345678" |
| ==authmode== | 认证模式 | WPA2_PSK |
| ==channel== | WiFi信道（1~13） | 6 |
| ==max_connection== | 最大连接数（1~10） | 4 |
| ==ssid_hidden== | 是否隐藏SSID | 0（显示） |
| ==bandwidth== | 带宽 | HT20（20MHz） |

> **注意**：本表「典型值」一列均为**示例值**，不是真实配置，实际使用请替换为自己的 SSID 与密码。

> [!important] 认证模式
> - `WIFI_AUTH_OPEN`：开放网络，==无密码==，不安全
> - `WIFI_AUTH_WEP`：WEP加密，==已过时==，不推荐
> - `WIFI_AUTH_WPA_PSK`：WPA加密
> - `WIFI_AUTH_WPA2_PSK`：==WPA2加密==，推荐使用
> - `WIFI_AUTH_WPA3_PSK`：WPA3加密，安全性最高

### 3. DHCP服务器

当ESP32-S3工作在AP模式时，会 ==自动启动DHCP服务器==，为连接的设备分配IP地址：

```
默认DHCP配置：
  网关地址: 192.168.4.1 (ESP32-S3的IP)
  IP范围:   192.168.4.2 ~ 192.168.4.254
  子网掩码: 255.255.255.0
  DNS服务器: 192.168.4.1
```

> [!tip] 自定义DHCP
> 可以通过 `esp_netif_ip_addr()` 和DHCP选项API自定义网段、DNS等参数。如果需要修改默认网段，在创建AP接口之前设置。

### 4. 带宽设置

WiFi带宽影响传输速度和覆盖范围：

| 带宽 | 速度 | 覆盖范围 | 抗干扰 |
|------|------|---------|--------|
| HT20（20MHz） | 较慢 | ==较远== | ==较强== |
| HT40（40MHz） | ==较快== | 较近 | 较弱 |

> [!warning] 带宽选择
> - 在2.4GHz频段拥挤的环境（如公寓楼），建议使用 ==HT20== 以减少干扰
> - 在干扰较少的环境，使用 ==HT40== 可以获得更高的传输速度
> - 使用 `esp_wifi_set_bandwidth()` 设置带宽

### 5. AP模式应用场景

| 场景 | 说明 |
|------|------|
| ==设备配网== | 设备出厂时创建热点，手机连接后配置WiFi信息 |
| 局域网控制 | 手机通过AP直接控制设备，无需路由器 |
| 数据传输 | 设备之间通过AP模式传输数据 |
| 离线工作 | 无路由器时，设备仍可组成局域网 |
| 网页配置 | 设备创建热点，用户通过浏览器访问配置页面 |

## 关键API函数

### 创建AP网络接口

```c
#include "esp_netif.h"

/**
 * @brief  创建默认AP网络接口
 * @retval 网络接口句柄
 */
esp_netif_t *esp_netif_create_default_wifi_ap(void);
```

### AP配置结构体

```c
#include "esp_wifi.h"

/**
 * WiFi配置联合体中的AP配置
 */
typedef struct {
    uint8_t ssid[32];           /* 热点SSID */
    uint8_t password[64];       /* 热点密码（最少8位） */
    uint8_t ssid_len;           /* SSID长度（0表示自动计算） */
    uint8_t channel;            /* WiFi信道 (1~13) */
    wifi_auth_mode_t authmode;  /* 认证模式 */
    uint8_t ssid_hidden;        /* 是否隐藏SSID (0=显示, 1=隐藏) */
    uint8_t max_connection;     /* 最大连接数 (1~10) */
    uint16_t beacon_interval;   /* 信标间隔 (100~6000ms, 默认100ms) */
} wifi_ap_config_t;

/**
 * WiFi配置联合体
 */
typedef union {
    wifi_ap_config_t ap;        /* AP配置 */
    wifi_sta_config_t sta;      /* STA配置 */
} wifi_config_t;
```

### 设置AP配置

```c
/**
 * @brief  设置WiFi配置（AP模式）
 * @param  interface: WiFi接口 (WIFI_IF_AP)
 * @param  config: AP配置结构体
 */
esp_err_t esp_wifi_set_config(wifi_interface_t interface,
                               const wifi_config_t *config);

/**
 * @brief  获取当前AP配置
 */
esp_err_t esp_wifi_get_config(wifi_interface_t interface,
                               wifi_config_t *config);
```

### 带宽设置

```c
/**
 * @brief  设置WiFi带宽
 * @param  interface: WiFi接口 (WIFI_IF_AP)
 * @param  bw: 带宽
 *   - WIFI_BW_HT20: 20MHz
 *   - WIFI_BW_HT40: 40MHz
 */
esp_err_t esp_wifi_set_bandwidth(wifi_interface_t interface,
                                  wifi_bandwidth_t bw);
```

### 获取已连接的设备列表

```c
/**
 * @brief  获取已连接到AP的设备列表
 * @param  sta: 设备信息数组
 * @param  sta_num: 设备数量（输入/输出）
 */
esp_err_t esp_wifi_ap_get_sta_list(
    wifi_sta_list_t *sta);

/**
 * @brief  获取已连接设备的IP信息
 * @param  wifi_sta_list: 设备MAC列表
 * @param  netif_sta_list: 设备IP列表
 */
esp_err_t esp_netif_get_sta_list(
    const wifi_sta_list_t *wifi_sta_list,
    esp_netif_sta_list_t *netif_sta_list);
```

### AP事件

| 事件 | 说明 |
|------|------|
| `WIFI_EVENT_AP_START` | AP热点已启动 |
| `WIFI_EVENT_AP_STOP` | AP热点已停止 |
| `WIFI_EVENT_AP_STACONNECTED` | 有设备连接到AP |
| `WIFI_EVENT_AP_STADISCONNECTED` | 有设备断开连接 |

## 代码示例

### 创建WiFi热点

```c
#include "esp_log.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "nvs_flash.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <string.h>

static const char *TAG = "WiFi_AP";

/* 热点配置 */
#define AP_SSID           "ESP32-S3_Hotspot"
#define AP_PASSWORD       "esp3245678"
#define AP_CHANNEL        6
#define AP_MAX_CONNECTION 4

/**
 * @brief  WiFi事件处理函数
 */
static void wifi_event_handler(void *arg,
                                esp_event_base_t event_base,
                                int32_t event_id,
                                void *event_data)
{
    if (event_id == WIFI_EVENT_AP_START)
    {
        ESP_LOGI(TAG, "WiFi热点已启动");
        ESP_LOGI(TAG, "SSID: %s", AP_SSID);
        ESP_LOGI(TAG, "密码: %s", AP_PASSWORD);
        ESP_LOGI(TAG, "信道: %d", AP_CHANNEL);
    }
    else if (event_id == WIFI_EVENT_AP_STACONNECTED)
    {
        wifi_event_ap_staconnected_t *event =
            (wifi_event_ap_staconnected_t *)event_data;
        ESP_LOGI(TAG, "设备连接: MAC=" MACSTR ", AID=%d",
                 MAC2STR(event->mac), event->aid);
    }
    else if (event_id == WIFI_EVENT_AP_STADISCONNECTED)
    {
        wifi_event_ap_stadisconnected_t *event =
            (wifi_event_ap_stadisconnected_t *)event_data;
        ESP_LOGI(TAG, "设备断开: MAC=" MACSTR ", AID=%d",
                 MAC2STR(event->mac), event->aid);
    }
}

/**
 * @brief  打印已连接设备信息
 */
void print_connected_stations(void)
{
    wifi_sta_list_t wifi_sta_list;
    esp_netif_sta_list_t netif_sta_list;

    /* 获取MAC地址列表 */
    esp_wifi_ap_get_sta_list(&wifi_sta_list);

    /* 获取IP地址列表 */
    esp_netif_get_sta_list(&wifi_sta_list, &netif_sta_list);

    ESP_LOGI(TAG, "已连接设备数: %d", wifi_sta_list.num);

    for (int i = 0; i < wifi_sta_list.num; i++)
    {
        ESP_LOGI(TAG, "设备 %d: MAC=" MACSTR ", IP=%s",
                 i + 1,
                 MAC2STR(wifi_sta_list.sta[i].mac),
                 ip4addr_ntoa(&netif_sta_list.sta[i].ip));
    }
}

/**
 * @brief  WiFi AP模式初始化
 */
void wifi_ap_init(void)
{
    /* 1. 初始化NVS */
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES ||
        ret == ESP_ERR_NVS_NEW_VERSION_FOUND)
    {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    /* 2. 初始化网络接口 */
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    /* 3. 创建默认AP网络接口 */
    esp_netif_create_default_wifi_ap();

    /* 4. 初始化WiFi驱动 */
    wifi_init_config_t cfg = wifi_init_config_default();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));

    /* 5. 注册事件处理 */
    esp_event_handler_register(WIFI_EVENT,
                                ESP_EVENT_ANY_ID,
                                wifi_event_handler, NULL);

    /* 6. 设置AP模式 */
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_AP));

    /* 7. 配置AP参数 */
    wifi_config_t ap_config = {
        .ap = {
            .ssid = AP_SSID,
            .password = AP_PASSWORD,
            .ssid_len = strlen(AP_SSID),
            .channel = AP_CHANNEL,
            .authmode = WIFI_AUTH_WPA2_PSK,
            .ssid_hidden = 0,
            .max_connection = AP_MAX_CONNECTION,
            .beacon_interval = 100,
        },
    };

    ESP_ERROR_CHECK(esp_wifi_set_config(
        WIFI_IF_AP, &ap_config));

    /* 8. 设置带宽为20MHz */
    ESP_ERROR_CHECK(esp_wifi_set_bandwidth(
        WIFI_IF_AP, WIFI_BW_HT20));

    /* 9. 启动WiFi */
    ESP_ERROR_CHECK(esp_wifi_start());

    ESP_LOGI(TAG, "WiFi热点初始化完成!");
    ESP_LOGI(TAG, "请在WiFi设置中搜索 '%s' 并连接",
             AP_SSID);
}

void app_main(void)
{
    wifi_ap_init();

    /* 定期打印已连接设备信息 */
    while (1)
    {
        vTaskDelay(pdMS_TO_TICKS(10000));
        print_connected_stations();
    }
}
```

### 开放热点（无密码）

```c
/* 创建开放热点（无密码） */
wifi_config_t open_ap_config = {
    .ap = {
        .ssid = "ESP32_Open",
        .password = "",              /* 空密码 */
        .ssid_len = strlen("ESP32_Open"),
        .channel = 1,
        .authmode = WIFI_AUTH_OPEN,  /* 开放认证 */
        .max_connection = 4,
    },
};
esp_wifi_set_config(WIFI_IF_AP, &open_ap_config);
```

## 注意事项

> [!warning] 密码长度
> - WPA2密码 ==最少8个字符==，否则配置会失败
> - 密码最多63个字符
> - 开放网络（`WIFI_AUTH_OPEN`）不需要密码

> [!warning] 最大连接数
> - ESP32-S3 AP模式最多支持 ==4个同时连接== 的设备（默认配置）
> - 可以通过menuconfig修改最大连接数（最多10个）
> - 连接数越多，每个设备的带宽越少

> [!tip] 信道选择
> - 2.4GHz频段有 ==1~13个信道==（中国/欧洲），美国仅1~11
> - 相邻信道会互相干扰，建议使用 ==1、6、11== 三个不重叠信道
> - 可以通过扫描周围环境选择干扰最少的信道

> [!tip] 隐藏SSID
> - 设置 `ssid_hidden = 1` 可以隐藏热点名称
> - 隐藏SSID ==不能提供安全性==，只是增加了被发现难度
> - 某些设备可能无法连接隐藏SSID的热点

> [!note] AP模式下的服务器
> - AP模式下，ESP32-S3可以运行 ==HTTP服务器==、==MQTT Broker== 等网络服务
> - 连接到热点的设备可以通过 ==192.168.4.1== 访问ESP32-S3上的服务
> - 常用于 ==Web配网页面==、==设备管理界面== 等

> [!important] 与STA模式共存
> - AP模式和STA模式可以 ==同时工作==（AP+STA模式），参见 [[49-WiFi路由]]
> - 同时工作时需要注意信道匹配和IP网段不冲突
> - AP+STA模式下，两个接口共享同一个WiFi射频

## 相关链接

- [[49-WiFi路由]] - WiFi路由/中继（上一章）
- [[51-WiFi一键配网]] - WiFi一键配网（下一章）

---

> 上一篇：[[49-WiFi路由]] | 下一篇：[[51-WiFi一键配网]]
